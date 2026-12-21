"""Run the pinned MIMIR-TGV² model with source-grouped, observation-only selection.

All inputs and generated outputs are kept outside the product checkout. The
upstream source is imported as-is; this runner changes only the evaluation
protocol by withholding complete source gathers and selecting checkpoints on
their held-out travel-time residuals. Model-space scores are computed after
selection and are never exposed to the trainer.
"""

from __future__ import annotations

import argparse
import csv
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import json
import math
import platform
import threading
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, distributions, version
from pathlib import Path
from typing import Sequence

import numpy as np
import psutil
import skfmm
import torch

PINNED_COMMIT = "c7fb9c6a5839662ad2dd4a60869dec2dd74927a0"
BENCHMARKS = ("gaussian_anomaly", "layered", "curvefault_lookalike")


class PeakRssSampler:
    """Sample whole-process resident memory during one bounded run."""

    def __init__(self, interval_s: float = 0.05) -> None:
        self.process = psutil.Process()
        self.interval_s = interval_s
        self.baseline_bytes = self.process.memory_info().rss
        self.peak_bytes = self.baseline_bytes
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample_loop, daemon=True)

    def _sample(self) -> None:
        try:
            self.peak_bytes = max(self.peak_bytes, self.process.memory_info().rss)
        except psutil.Error:
            pass

    def _sample_loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            self._sample()

    def start(self) -> None:
        self._sample()
        self._thread.start()

    def stop(self) -> tuple[int, int]:
        self._stop.set()
        self._thread.join()
        self._sample()
        return self.baseline_bytes, self.peak_bytes


def source_group_partitions(
    sources: np.ndarray,
    validation_fraction: float = 0.25,
    test_fraction: float = 0.25,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Split complete source gathers into train, validation and untouched test."""
    points = np.asarray(sources, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 2 or len(points) < 4:
        raise ValueError("sources must be an (n, 2) array with at least four rows")
    if not 0.0 < validation_fraction < 1.0 or not 0.0 < test_fraction < 1.0:
        raise ValueError("validation and test fractions must each be strictly between 0 and 1")
    if validation_fraction + test_fraction >= 1.0:
        raise ValueError("validation and test fractions must sum to less than 1")

    unique_sources, inverse = np.unique(points, axis=0, return_inverse=True)
    if len(unique_sources) < 4:
        raise ValueError("at least four distinct source groups are required")
    # Classify unique source positions from the repeated wall coordinate. The
    # shared corner belongs to both lines, so a tie is assigned to the left
    # stratum while its *entire* gather remains one indivisible group.
    _, x_inverse, x_counts = np.unique(
        unique_sources[:, 0], return_inverse=True, return_counts=True,
    )
    _, z_inverse, z_counts = np.unique(
        unique_sources[:, 1], return_inverse=True, return_counts=True,
    )
    left_wall = x_counts[x_inverse] >= z_counts[z_inverse]
    if not np.any(left_wall) or np.all(left_wall):
        raise ValueError("each source-wall stratum needs at least two groups")

    rng = np.random.default_rng(seed)
    validation_groups: list[int] = []
    test_groups: list[int] = []
    for group in (np.flatnonzero(left_wall), np.flatnonzero(~left_wall)):
        if len(group) < 4:
            raise ValueError("each source-wall stratum needs at least four groups")
        n_val = max(1, math.ceil(len(group) * validation_fraction))
        n_test = max(1, math.ceil(len(group) * test_fraction))
        while n_val + n_test > len(group) - 2:
            if n_val >= n_test and n_val > 1:
                n_val -= 1
            elif n_test > 1:
                n_test -= 1
            else:
                raise ValueError("split fractions leave fewer than two training groups per wall")
        permuted = rng.permutation(group)
        validation_groups.extend(permuted[:n_val].tolist())
        test_groups.extend(permuted[n_val:n_val + n_test].tolist())

    val_groups = np.zeros(len(unique_sources), dtype=bool)
    val_groups[validation_groups] = True
    test_group_mask = np.zeros(len(unique_sources), dtype=bool)
    test_group_mask[test_groups] = True
    val_mask = val_groups[inverse]
    test_mask = test_group_mask[inverse]
    train_mask = ~(val_mask | test_mask)
    if not train_mask.any() or not val_mask.any() or not test_mask.any():
        raise AssertionError("source-group partition produced an empty subset")
    train_groups = set(map(tuple, unique_sources[np.unique(inverse[train_mask])]))
    validation_sources = set(map(tuple, unique_sources[np.unique(inverse[val_mask])]))
    test_sources = set(map(tuple, unique_sources[np.unique(inverse[test_mask])]))
    if train_groups & validation_sources or train_groups & test_sources or validation_sources & test_sources:
        raise AssertionError("source group leaked across train, validation and test")
    return train_mask, val_mask, test_mask


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def split_algorithm_sha256() -> str:
    """Hash only the canonical source-group partition function, not runner metadata."""
    import inspect

    source = inspect.getsource(source_group_partitions).encode("utf-8")
    return hashlib.sha256(source).hexdigest()


def eikonal_fmm_predictions(
    velocity: np.ndarray,
    sources: np.ndarray,
    receivers: np.ndarray,
    spec: object,
) -> np.ndarray:
    """Independently score receiver times with scikit-fmm on the selected grid."""
    grid = np.asarray(velocity, dtype=np.float64)
    src = np.asarray(sources, dtype=np.float64)
    rec = np.asarray(receivers, dtype=np.float64)
    nx, nz = int(spec.nx), int(spec.nz)
    if grid.shape != (nz, nx) or src.shape != rec.shape or src.ndim != 2 or src.shape[1] != 2:
        raise ValueError("grid and source/receiver array dimensions do not match the model spec")
    if not np.all(np.isfinite(grid)) or np.any(grid <= 0):
        raise ValueError("velocity grid must be finite and strictly positive")

    dx = (spec.domain_x[1] - spec.domain_x[0]) / (nx - 1)
    dz = (spec.domain_z[1] - spec.domain_z[0]) / (nz - 1)
    if not np.isclose(dx, dz, rtol=1e-9, atol=1e-12):
        raise ValueError(f"scikit-fmm scoring requires square cells; got dx={dx}, dz={dz}")

    fx = (rec[:, 0] - spec.domain_x[0]) / dx
    fz = (rec[:, 1] - spec.domain_z[0]) / dz
    fx = np.clip(fx, 0.0, nx - 1.0)
    fz = np.clip(fz, 0.0, nz - 1.0)
    j0 = np.floor(fx).astype(int)
    i0 = np.floor(fz).astype(int)
    j1 = np.clip(j0 + 1, 0, nx - 1)
    i1 = np.clip(i0 + 1, 0, nz - 1)
    tx, tz = fx - j0, fz - i0

    prediction = np.empty(len(src), dtype=np.float64)
    unique_sources, inverse = np.unique(src, axis=0, return_inverse=True)
    for source_id, source in enumerate(unique_sources):
        rows = np.flatnonzero(inverse == source_id)
        phi = np.ones((nz, nx), dtype=np.float64)
        col = int(round((source[0] - spec.domain_x[0]) / dx))
        row = int(round((source[1] - spec.domain_z[0]) / dz))
        phi[int(np.clip(row, 0, nz - 1)), int(np.clip(col, 0, nx - 1))] = -1.0
        travel_time = np.asarray(skfmm.travel_time(phi, grid, dx=dx), dtype=np.float64)
        values = (
            (1 - tz[rows]) * ((1 - tx[rows]) * travel_time[i0[rows], j0[rows]]
                              + tx[rows] * travel_time[i0[rows], j1[rows]])
            + tz[rows] * ((1 - tx[rows]) * travel_time[i1[rows], j0[rows]]
                          + tx[rows] * travel_time[i1[rows], j1[rows]])
        )
        prediction[rows] = values
    return prediction


def _git_commit(root: Path) -> str:
    import subprocess

    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _outside_product(path: Path, product_root: Path, label: str) -> Path:
    resolved = path.resolve()
    if resolved == product_root or product_root in resolved.parents:
        raise ValueError(f"{label} must be outside the product checkout: {resolved}")
    return resolved


def run(args: argparse.Namespace) -> Path:
    product_root = Path(__file__).resolve().parents[2]
    product_commit = _git_commit(product_root)
    source_root = _outside_product(Path(args.mimir_root), product_root, "MIMIR source")
    output_root = _outside_product(Path(args.output_root), product_root, "output root")
    if _git_commit(source_root) != PINNED_COMMIT:
        raise ValueError(f"MIMIR source must be pinned at {PINNED_COMMIT}")
    if not (source_root / "src" / "mimir").is_dir():
        raise FileNotFoundError(f"MIMIR package source not found under {source_root / 'src'}")
    sys.path.insert(0, str(source_root / "src"))

    from mimir.data.acquisition import cross_well_layout, sample_observed_travel_times
    from mimir.data.benchmarks import BenchmarkSpec
    from mimir.fields import NeuralVelocityField
    from mimir.fields.neural_velocity_field import NVFConfig
    from mimir.losses import AuxFieldConfig, AuxiliaryVectorField
    from mimir.physics.ray_tracing import batched_straight_ray_travel_time
    from mimir.training import TGVTrainer, TGVTrainingConfig
    from mimir.utils import resolve_device, set_global_seed

    device = resolve_device(args.device)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_root = output_root / f"mimir-heldout-{run_id}"
    run_root.mkdir(parents=True, exist_ok=False)
    rows: list[dict[str, object]] = []

    for benchmark in args.benchmarks:
        archive_path = source_root / "data" / "synthetic" / f"{benchmark}.npz"
        if not archive_path.is_file():
            raise FileNotFoundError(f"run the pinned upstream generator first: {archive_path}")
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
            src_np, rec_np, observed_np = sample_observed_travel_times(
                truth, spec, geometry, noise_pct=5.0,
                rng=np.random.default_rng(seed + 1),
            )
            train_mask, validation_mask, test_mask = source_group_partitions(
                src_np,
                validation_fraction=args.validation_fraction,
                test_fraction=args.test_fraction,
                seed=seed + args.split_seed_offset,
            )
            src = torch.from_numpy(src_np).to(device)
            rec = torch.from_numpy(rec_np).to(device)
            observed = torch.from_numpy(observed_np).to(device)
            train_index = torch.from_numpy(train_mask).to(device=device, dtype=torch.bool)
            validation_index = torch.from_numpy(validation_mask).to(device=device, dtype=torch.bool)
            test_index = torch.from_numpy(test_mask).to(device=device, dtype=torch.bool)

            host_memory = PeakRssSampler()
            host_memory.start()
            field = NeuralVelocityField(NVFConfig(
                domain_x=spec.domain_x, domain_z=spec.domain_z, base_velocity=3.0,
                velocity_range=(2.0, 5.5), fourier_dim=64, fourier_scale=4.0,
                hidden=128, depth=4, activation="tanh",
            )).to(device)
            auxiliary = AuxiliaryVectorField(AuxFieldConfig(
                domain_x=spec.domain_x, domain_z=spec.domain_z,
                fourier_dim=32, fourier_scale=2.0, hidden=64,
                depth=3, activation="tanh",
            )).to(device)

            class HeldOutTGVTrainer(TGVTrainer):
                @torch.no_grad()
                def _validate(self) -> dict:
                    self.field.eval()
                    prediction = batched_straight_ray_travel_time(
                        self.field, src[validation_index], rec[validation_index],
                        n_samples=self.cfg.ray_samples,
                    )
                    residual = prediction - observed[validation_index]
                    rmse = torch.sqrt(torch.mean(residual.square()))
                    self.latest_validation_mae = float(residual.abs().mean().cpu())
                    # Parent fit() uses the existing rmse checkpoint key only.
                    # SSIM and correlation against the target are intentionally omitted.
                    return {"rmse": float(rmse.cpu()), "ssim": float("nan"),
                            "pearson": float("nan")}

            run_dir = run_root / benchmark / f"seed_{seed}"
            config = TGVTrainingConfig(
                iterations=args.iterations, learning_rate=5e-3,
                lr_schedule="cosine", warmup_iters=200, grad_clip=1.0,
                data_loss="huber", huber_delta=0.05, smoothness_weight=1.0,
                smoothness_grid=64, ray_samples=64, val_every=100, log_every=200,
                save_best=True, save_last=False, out_dir=str(run_dir),
                tgv_alpha_0=1.0, tgv_alpha_1=2.0,
            )
            trainer = HeldOutTGVTrainer(
                field=field, aux_field=auxiliary,
                sources=src[train_mask], receivers=rec[train_mask],
                observed_tt=observed[train_mask], truth_grid=None, cfg=config,
            )
            if device.type == "cuda":
                torch.cuda.reset_peak_memory_stats(device)
                torch.cuda.synchronize(device)
            started = time.perf_counter()
            training_log_path = run_dir / "training.log"
            with training_log_path.open("w", encoding="utf-8") as training_log:
                with redirect_stdout(training_log), redirect_stderr(training_log):
                    state = trainer.fit()
            if device.type == "cuda":
                torch.cuda.synchronize(device)
            elapsed = time.perf_counter() - started

            checkpoint = torch.load(run_dir / "best.pt", map_location=device, weights_only=False)
            field.load_state_dict(checkpoint["model_state_dict"])
            field.eval()
            with torch.no_grad():
                train_residual = batched_straight_ray_travel_time(
                    field, src[train_index], rec[train_index], n_samples=64,
                ) - observed[train_index]
                heldout_residual = batched_straight_ray_travel_time(
                    field, src[validation_index], rec[validation_index], n_samples=64,
                ) - observed[validation_index]
                test_residual = batched_straight_ray_travel_time(
                    field, src[test_index], rec[test_index], n_samples=64,
                ) - observed[test_index]
                velocity = field.velocity_grid(spec.nx, spec.nz).cpu().numpy()
            eikonal_started = time.perf_counter()
            eikonal_prediction = eikonal_fmm_predictions(
                velocity, src_np[test_mask], rec_np[test_mask], spec,
            )
            truth_eikonal_prediction = eikonal_fmm_predictions(
                truth, src_np[test_mask], rec_np[test_mask], spec,
            )
            eikonal_elapsed = time.perf_counter() - eikonal_started
            eikonal_test_residual = eikonal_prediction - observed_np[test_mask]
            truth_eikonal_test_residual = truth_eikonal_prediction - observed_np[test_mask]
            peak_allocated = (torch.cuda.max_memory_allocated(device)
                              if device.type == "cuda" else None)
            peak_reserved = (torch.cuda.max_memory_reserved(device)
                             if device.type == "cuda" else None)
            host_rss_before, host_peak_rss = host_memory.stop()
            row = {
                "benchmark": benchmark,
                "seed": seed,
                "train_rays": int(train_mask.sum()),
                "validation_rays": int(validation_mask.sum()),
                "test_rays": int(test_mask.sum()),
                "train_sources": int(np.unique(src_np[train_mask], axis=0).shape[0]),
                "validation_sources": int(np.unique(src_np[validation_mask], axis=0).shape[0]),
                "test_sources": int(np.unique(src_np[test_mask], axis=0).shape[0]),
                "selected_iteration": int(checkpoint["iter"]),
                "selected_validation_tt_rmse_s": float(state.best_val_rmse),
                "selected_validation_tt_mae_s": float(heldout_residual.abs().mean().cpu()),
                "final_train_tt_rmse_s": float(torch.sqrt(torch.mean(train_residual.square())).cpu()),
                "final_validation_tt_rmse_s": float(torch.sqrt(torch.mean(heldout_residual.square())).cpu()),
                "final_test_tt_rmse_s": float(torch.sqrt(torch.mean(test_residual.square())).cpu()),
                "final_test_tt_mae_s": float(test_residual.abs().mean().cpu()),
                "post_selection_eikonal_test_tt_rmse_s": float(
                    np.sqrt(np.mean(eikonal_test_residual ** 2)),
                ),
                "post_selection_eikonal_test_tt_mae_s": float(
                    np.mean(np.abs(eikonal_test_residual)),
                ),
                "post_selection_eikonal_evaluation_s": eikonal_elapsed,
                "diagnostic_oracle_truth_eikonal_test_tt_rmse_s": float(
                    np.sqrt(np.mean(truth_eikonal_test_residual ** 2)),
                ),
                "diagnostic_oracle_truth_eikonal_test_tt_mae_s": float(
                    np.mean(np.abs(truth_eikonal_test_residual)),
                ),
                "post_selection_velocity_rmse_km_s": float(np.sqrt(np.mean((velocity - truth) ** 2))),
                "elapsed_s": elapsed,
                "host_rss_before_bytes": host_rss_before,
                "host_peak_rss_bytes": host_peak_rss,
                "host_peak_rss_delta_bytes": max(0, host_peak_rss - host_rss_before),
                "host_rss_sample_interval_ms": 50,
                "gpu_peak_allocated_bytes": peak_allocated,
                "gpu_peak_reserved_bytes": peak_reserved,
                "gpu_name": torch.cuda.get_device_name(device) if device.type == "cuda" else None,
                "checkpoint_sha256": sha256_file(run_dir / "best.pt"),
                "training_log_sha256": sha256_file(training_log_path),
            }
            rows.append(row)
            (run_dir / "heldout_metrics.json").write_text(
                json.dumps(row, indent=2) + "\n", encoding="utf-8",
            )
            print(json.dumps(row, sort_keys=True), flush=True)

    with (run_root / "results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    package_versions = {}
    for name in ("torch", "numpy", "scipy", "scikit-image", "scikit-fmm", "tqdm", "psutil"):
        try:
            package_versions[name] = version(name)
        except PackageNotFoundError:
            package_versions[name] = None
    full_environment = {
        str(dist.metadata.get("Name", "unknown")): dist.version
        for dist in distributions()
    }
    manifest = {
        "protocol": "source-grouped train/validation/test with observation-only MIMIR-TGV2 selection",
        "score_semantics": {
            "post_selection_eikonal_test": "Independent scikit-fmm test predictions from the selected inferred velocity model.",
            "diagnostic_oracle_truth_eikonal_test": "Post-selection diagnostic using the known synthetic truth grid; combines noise and independent-solver/discretization differences, is not a candidate score or pure noise floor.",
        },
        "mimir_commit": PINNED_COMMIT,
        "product_commit": product_commit,
        "runner_sha256": sha256_file(Path(__file__).resolve()),
        "split_algorithm_sha256": split_algorithm_sha256(),
        "device": str(device),
        "torch_cuda": torch.version.cuda,
        "gpu_name": torch.cuda.get_device_name(device) if device.type == "cuda" else None,
        "python": sys.version,
        "platform": platform.platform(),
        "packages": package_versions,
        "environment_packages": dict(sorted(full_environment.items(), key=lambda item: item[0].casefold())),
        "benchmarks": list(args.benchmarks),
        "seeds": list(args.seeds),
        "iterations": args.iterations,
        "validation_fraction": args.validation_fraction,
        "test_fraction": args.test_fraction,
        "split_seed_offset": args.split_seed_offset,
        "source_data_sha256": {
            name: sha256_file(source_root / "data" / "synthetic" / f"{name}.npz")
            for name in args.benchmarks
        },
        "source_code_sha256": {
            rel: sha256_file(source_root / rel)
            for rel in (
                "scripts/40_train_tgv.py",
                "src/mimir/training/tgv_trainer.py",
                "src/mimir/training/trainer.py",
                "src/mimir/physics/ray_tracing.py",
                "src/mimir/data/acquisition.py",
            )
        },
        "results_sha256": sha256_file(run_root / "results.csv"),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "rows": rows,
    }
    (run_root / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8",
    )
    return run_root


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mimir-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--benchmarks", nargs="+", choices=BENCHMARKS, default=list(BENCHMARKS))
    parser.add_argument("--seeds", nargs="+", type=int,
                        default=[20260507 + 17 * i for i in range(5)])
    parser.add_argument("--iterations", type=int, default=8000)
    parser.add_argument("--validation-fraction", type=float, default=0.25)
    parser.add_argument("--test-fraction", type=float, default=0.25)
    parser.add_argument("--split-seed-offset", type=int, default=99173)
    args = parser.parse_args(argv)
    if args.iterations < 1:
        parser.error("--iterations must be positive")
    if not args.seeds or len(set(args.seeds)) != len(args.seeds):
        parser.error("--seeds must be non-empty and unique")
    if (not 0 < args.validation_fraction < 1 or not 0 < args.test_fraction < 1
            or args.validation_fraction + args.test_fraction >= 1):
        parser.error("validation and test fractions must be positive and sum to less than one")
    return args


if __name__ == "__main__":
    print(run(parse_args()))
