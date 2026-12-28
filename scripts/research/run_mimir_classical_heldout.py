"""Run a leakage-safe FMM/curved-ray/LSMR control on the MIMIR cases.

The solver, forward operator, ray tracer, sparse path Jacobian, and LSMR update
are imported from the pinned MIMIR source. This runner changes checkpoint
selection only: it holds complete source gathers out for validation and test,
selects the iteration by validation travel-time RMSE, and never passes truth to
the optimizer. The fixed damping/smoothing values are the upstream CLI defaults;
the truth-tuned upstream grid search is deliberately not run.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
import platform
import runpy
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import numpy as np

PINNED_COMMIT = "c7fb9c6a5839662ad2dd4a60869dec2dd74927a0"
BENCHMARKS = ("gaussian_anomaly", "layered", "curvefault_lookalike")
SHARED = runpy.run_path(str(Path(__file__).with_name("run_mimir_heldout.py")))
source_group_partitions = SHARED["source_group_partitions"]
eikonal_fmm_predictions = SHARED["eikonal_fmm_predictions"]
sha256_file = SHARED["sha256_file"]
split_algorithm_sha256 = SHARED["split_algorithm_sha256"]
PeakRssSampler = SHARED["PeakRssSampler"]


def _git_commit(root: Path) -> str:
    import subprocess

    return subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
        capture_output=True, text=True,
    ).stdout.strip()


def _outside_product(path: Path, product_root: Path, label: str) -> Path:
    resolved = path.resolve()
    if resolved == product_root or product_root in resolved.parents:
        raise ValueError(f"{label} must be outside the product checkout: {resolved}")
    return resolved


def _predict_fmm(velocity: np.ndarray, sources: np.ndarray, receivers: np.ndarray, spec: object) -> np.ndarray:
    return eikonal_fmm_predictions(velocity, sources, receivers, spec)


def _fit_observation_selected(
    spec: object,
    train_sources: np.ndarray,
    train_receivers: np.ndarray,
    train_observed: np.ndarray,
    validation_sources: np.ndarray,
    validation_receivers: np.ndarray,
    validation_observed: np.ndarray,
    *,
    max_iter: int,
    damping: float,
    smoothing: float,
    step_size: float = 0.5,
    n_path_samples: int = 1024,
) -> tuple[np.ndarray, dict[str, object]]:
    """FMM/LSMR inversion with per-iteration observation-only selection."""
    from mimir.baselines.eikonal_tomography import (
        _back_trace_rays_batched,
        _build_2d_laplacian,
        _build_jacobian,
        _bilinear_interp,
        _fmm_travel_time_field,
        _solve_regularized_lsmr,
    )

    nz, nx = int(spec.nz), int(spec.nx)
    config = type("Cfg", (), {
        "base_velocity": 3.0, "velocity_min": 2.0, "velocity_max": 5.5,
        "max_iter": max_iter, "step_size": step_size, "rmse_tol": 1e-5,
        "plateau_iters": 5, "damping": damping, "smoothing": smoothing,
        "ray_max_steps": 4000, "ray_step_frac": 0.4,
        "n_path_samples": n_path_samples, "lsmr_atol": 1e-6,
        "lsmr_btol": 1e-6, "lsmr_maxiter": 400,
    })()
    laplacian = _build_2d_laplacian(spec)
    velocity = np.full((nz, nx), config.base_velocity, dtype=np.float64)
    sources = np.asarray(train_sources, dtype=np.float64)
    receivers = np.asarray(train_receivers, dtype=np.float64)
    observed = np.asarray(train_observed, dtype=np.float64)
    unique_sources, source_inverse = np.unique(sources, axis=0, return_inverse=True)
    history: list[dict[str, float | int]] = []
    best_rmse = math.inf
    best_iteration = -1
    best_velocity: np.ndarray | None = None
    plateau_count = 0
    previous_val_rmse = math.inf

    for iteration in range(config.max_iter):
        predicted = np.empty(len(observed), dtype=np.float64)
        ray_paths: list[np.ndarray | None] = [None] * len(observed)
        for source_id, source in enumerate(unique_sources):
            rows = np.flatnonzero(source_inverse == source_id)
            tt_field = _fmm_travel_time_field(velocity, source, spec)
            recs = receivers[rows]
            predicted[rows] = _bilinear_interp(tt_field, recs[:, 0], recs[:, 1], spec)
            paths = _back_trace_rays_batched(
                tt_field, source, recs, spec,
                max_steps=config.ray_max_steps, step_frac=config.ray_step_frac,
            )
            for row, path in zip(rows, paths, strict=True):
                ray_paths[int(row)] = path

        train_residual = observed - predicted
        train_rmse = float(np.sqrt(np.mean(train_residual ** 2)))
        if any(path is None for path in ray_paths):
            raise RuntimeError("curved-ray trace omitted one or more training paths")
        jacobian = _build_jacobian(
            [path for path in ray_paths if path is not None], spec,
            n_samples=config.n_path_samples,
        )
        update = _solve_regularized_lsmr(
            jacobian, train_residual, laplacian, config.damping, config.smoothing,
            atol=config.lsmr_atol, btol=config.lsmr_btol, maxiter=config.lsmr_maxiter,
        ).reshape(nz, nx)
        slowness = np.clip(
            1.0 / velocity + config.step_size * update,
            1.0 / config.velocity_max, 1.0 / config.velocity_min,
        )
        velocity = 1.0 / slowness

        validation_prediction = _predict_fmm(
            velocity, validation_sources, validation_receivers, spec,
        )
        validation_residual = validation_prediction - validation_observed
        validation_rmse = float(np.sqrt(np.mean(validation_residual ** 2)))
        validation_mae = float(np.mean(np.abs(validation_residual)))
        history.append({
            "iteration": iteration + 1,
            "train_tt_rmse_s": train_rmse,
            "validation_tt_rmse_s": validation_rmse,
            "validation_tt_mae_s": validation_mae,
            "update_l2": float(np.linalg.norm(update)),
        })
        if validation_rmse < best_rmse:
            best_rmse = validation_rmse
            best_iteration = iteration + 1
            best_velocity = velocity.copy()
        if train_rmse < config.rmse_tol:
            break
        if validation_rmse >= previous_val_rmse - 1e-5:
            plateau_count += 1
        else:
            plateau_count = 0
        if plateau_count >= config.plateau_iters:
            break
        previous_val_rmse = validation_rmse

    if best_velocity is None:
        raise RuntimeError("observation-selected FMM/LSMR produced no validation checkpoint")
    return best_velocity, {
        "selected_iteration": best_iteration,
        "selected_validation_tt_rmse_s": best_rmse,
        "history": history,
        "iterations_completed": len(history),
    }


def run(args: argparse.Namespace) -> Path:
    product_root = Path(__file__).resolve().parents[2]
    source_root = _outside_product(Path(args.mimir_root), product_root, "MIMIR source")
    output_root = _outside_product(Path(args.output_root), product_root, "output root")
    if _git_commit(source_root) != PINNED_COMMIT:
        raise ValueError(f"MIMIR source must be pinned at {PINNED_COMMIT}")
    product_commit = _git_commit(product_root)
    sys.path.insert(0, str(source_root / "src"))
    from mimir.data.acquisition import cross_well_layout, sample_observed_travel_times
    from mimir.data.benchmarks import BenchmarkSpec
    from mimir.utils import set_global_seed

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_root = output_root / f"mimir-classical-heldout-{run_id}"
    run_root.mkdir(parents=True, exist_ok=False)
    rows: list[dict[str, object]] = []

    for benchmark in args.benchmarks:
        archive_path = source_root / "data" / "synthetic" / f"{benchmark}.npz"
        archive = np.load(archive_path, allow_pickle=False)
        truth = archive["velocity"].astype(np.float32)
        spec = BenchmarkSpec(
            name=str(archive["name"]), nx=int(archive["nx"]), nz=int(archive["nz"]),
            domain_x=tuple(archive["domain_x"].tolist()),
            domain_z=tuple(archive["domain_z"].tolist()),
            velocity_min=float(archive["velocity_min"]),
            velocity_max=float(archive["velocity_max"]),
        )
        geometry = cross_well_layout(spec, n_sources_per_side=12, n_receivers_per_side=12)
        for seed in args.seeds:
            set_global_seed(seed)
            sources, receivers, observed = sample_observed_travel_times(
                truth, spec, geometry, noise_pct=5.0,
                rng=np.random.default_rng(seed + 1),
            )
            train_mask, validation_mask, test_mask = source_group_partitions(
                sources, seed=seed + args.split_seed_offset,
            )
            sampler = PeakRssSampler()
            sampler.start()
            started = time.perf_counter()
            velocity, state = _fit_observation_selected(
                spec,
                sources[train_mask], receivers[train_mask], observed[train_mask],
                sources[validation_mask], receivers[validation_mask], observed[validation_mask],
                max_iter=args.iterations, damping=args.damping, smoothing=args.smoothing,
            )
            prediction = _predict_fmm(velocity, sources[test_mask], receivers[test_mask], spec)
            elapsed = time.perf_counter() - started
            rss_before, rss_peak = sampler.stop()
            test_residual = prediction - observed[test_mask]
            row = {
                "benchmark": benchmark,
                "seed": seed,
                "train_sources": int(np.unique(sources[train_mask], axis=0).shape[0]),
                "validation_sources": int(np.unique(sources[validation_mask], axis=0).shape[0]),
                "test_sources": int(np.unique(sources[test_mask], axis=0).shape[0]),
                "train_rays": int(train_mask.sum()),
                "validation_rays": int(validation_mask.sum()),
                "test_rays": int(test_mask.sum()),
                "selected_iteration": state["selected_iteration"],
                "selected_validation_tt_rmse_s": state["selected_validation_tt_rmse_s"],
                "test_tt_rmse_s": float(np.sqrt(np.mean(test_residual ** 2))),
                "test_tt_mae_s": float(np.mean(np.abs(test_residual))),
                "post_selection_velocity_rmse_km_s": float(np.sqrt(np.mean((velocity - truth) ** 2))),
                "iterations_completed": state["iterations_completed"],
                "elapsed_s": elapsed,
                "host_rss_before_bytes": rss_before,
                "host_peak_rss_bytes": rss_peak,
                "host_peak_rss_delta_bytes": max(0, rss_peak - rss_before),
                "model_sha256": hashlib.sha256(velocity.astype("<f8").tobytes()).hexdigest(),
            }
            case_dir = run_root / benchmark / f"seed_{seed}"
            case_dir.mkdir(parents=True, exist_ok=False)
            np.save(case_dir / "velocity.npy", velocity.astype(np.float32))
            (case_dir / "history.json").write_text(
                json.dumps(state["history"], indent=2) + "\n", encoding="utf-8",
            )
            (case_dir / "metrics.json").write_text(
                json.dumps(row, indent=2) + "\n", encoding="utf-8",
            )
            print(json.dumps(row, sort_keys=True), flush=True)
            rows.append(row)
            with (run_root / "results.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

    manifest = {
        "protocol": "MIMIR pinned FMM/curved-ray/LSMR; fixed source CLI defaults; source-grouped train/validation/test; no truth passed to selection",
        "mimir_commit": PINNED_COMMIT,
        "product_commit": product_commit,
        "benchmarks": list(args.benchmarks),
        "seeds": list(args.seeds),
        "iterations": args.iterations,
        "validation_fraction": 0.25,
        "test_fraction": 0.25,
        "damping": args.damping,
        "smoothing": args.smoothing,
        "split_seed_offset": args.split_seed_offset,
        "source_data_sha256": {
            name: sha256_file(source_root / "data" / "synthetic" / f"{name}.npz")
            for name in args.benchmarks
        },
        "source_code_sha256": {
            relative: sha256_file(source_root / relative)
            for relative in (
                "scripts/10_baseline_eikonal_fmm.py",
                "src/mimir/baselines/eikonal_tomography.py",
                "src/mimir/data/acquisition.py",
                "src/mimir/data/benchmarks.py",
            )
        },
        "runner_sha256": sha256_file(Path(__file__).resolve()),
        "split_algorithm_sha256": split_algorithm_sha256(),
        "results_sha256": sha256_file(run_root / "results.csv"),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "packages": {
                name: importlib.metadata.version(name)
                for name in ("numpy", "scipy", "scikit-fmm", "scikit-image", "psutil")
            },
        },
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "results": rows,
    }
    (run_root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return run_root


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mimir-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--benchmarks", nargs="+", choices=BENCHMARKS, default=list(BENCHMARKS))
    parser.add_argument("--seeds", nargs="+", type=int,
                        default=[20260507 + 17 * i for i in range(5)])
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--damping", type=float, default=1e-3)
    parser.add_argument("--smoothing", type=float, default=20.0)
    parser.add_argument("--split-seed-offset", type=int, default=99173)
    args = parser.parse_args(argv)
    if args.iterations < 1 or args.damping < 0 or args.smoothing < 0:
        parser.error("iterations must be positive; damping and smoothing must be nonnegative")
    if not args.seeds or len(set(args.seeds)) != len(args.seeds):
        parser.error("--seeds must be non-empty and unique")
    return args


if __name__ == "__main__":
    print(run(parse_args()))
