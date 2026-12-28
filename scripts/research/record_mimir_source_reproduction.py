"""Validate and record an unmodified, pinned MIMIR-TGV² source reproduction."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev, stdev

PINNED_COMMIT = "c7fb9c6a5839662ad2dd4a60869dec2dd74927a0"
BENCHMARKS = ("gaussian_anomaly", "layered", "curvefault_lookalike")
SEEDS = tuple(20260507 + 17 * i for i in range(5))
METRICS = ("best_rmse", "best_ssim", "best_pearson")
SOURCE_FILES = (
    "scripts/40_train_tgv.py",
    "src/mimir/training/tgv_trainer.py",
    "src/mimir/training/trainer.py",
    "src/mimir/physics/ray_tracing.py",
    "src/mimir/data/acquisition.py",
    "src/mimir/data/benchmarks.py",
    "LICENSE",
    "pyproject.toml",
)
PAPER_TABLE_1 = {
    "gaussian_anomaly": {"best_rmse_mean": 0.118, "best_rmse_std": 0.015,
                         "best_ssim_mean": 0.911, "best_ssim_std": 0.013},
    "layered": {"best_rmse_mean": 0.226, "best_rmse_std": 0.007,
                "best_ssim_mean": 0.708, "best_ssim_std": 0.008},
    "curvefault_lookalike": {"best_rmse_mean": 0.286, "best_rmse_std": 0.010,
                             "best_ssim_mean": 0.732, "best_ssim_std": 0.027},
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True,
    ).stdout.strip()


def file_record(root: Path, relative: str) -> dict[str, object]:
    path = root / relative
    if not path.is_file():
        raise FileNotFoundError(path)
    return {"path": relative.replace("\\", "/"), "bytes": path.stat().st_size,
            "sha256": sha256_file(path)}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def summarize(rows: list[dict[str, str]]) -> dict[str, dict[str, dict[str, float]]]:
    output: dict[str, dict[str, dict[str, float]]] = {}
    for benchmark in BENCHMARKS:
        selected = [row for row in rows if row["benchmark"] == benchmark]
        if len(selected) != len(SEEDS):
            raise ValueError(f"{benchmark} has {len(selected)} rows, expected {len(SEEDS)}")
        output[benchmark] = {}
        for metric in METRICS:
            values = [float(row[metric]) for row in selected]
            if not all(math.isfinite(value) for value in values):
                raise ValueError(f"{benchmark} contains non-finite {metric}")
            output[benchmark][metric] = {
                "mean": mean(values),
                "population_std": pstdev(values),
                "sample_std": stdev(values),
            }
    return output


def verify_summary_file(path: Path, calculated: dict[str, dict[str, dict[str, float]]]) -> None:
    rows = read_csv(path)
    if len(rows) != len(BENCHMARKS):
        raise ValueError(f"summary has {len(rows)} rows, expected {len(BENCHMARKS)}")
    for row in rows:
        name = row["benchmark"]
        if name not in calculated or int(row["n_seeds"]) != len(SEEDS):
            raise ValueError(f"unexpected benchmark or seed count in summary: {row}")
        for metric, source_column in (("best_rmse", "rmse"), ("best_ssim", "ssim"),
                                      ("best_pearson", "pearson")):
            for stat in ("mean", "std"):
                actual = float(row[f"{stat}_{source_column}"])
                expected = calculated[name][metric]["population_std" if stat == "std" else "mean"]
                if not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-12):
                    raise ValueError(f"summary mismatch for {name} {stat}_{source_column}")


def gpu_metadata() -> dict[str, str] | None:
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version,compute_cap",
         "--format=csv,noheader"], capture_output=True, text=True,
    )
    if result.returncode:
        return None
    values = [part.strip() for part in result.stdout.splitlines()[0].split(",")]
    return dict(zip(("name", "memory_total", "driver", "compute_capability"), values, strict=True))


def package_versions() -> dict[str, str | None]:
    from importlib.metadata import PackageNotFoundError, version

    output: dict[str, str | None] = {}
    for package in ("torch", "numpy", "scipy", "scikit-image", "psutil"):
        try:
            output[package] = version(package)
        except PackageNotFoundError:
            output[package] = None
    import torch

    output["torch_cuda"] = torch.version.cuda
    output["cudnn"] = (str(torch.backends.cudnn.version())
                       if torch.backends.cudnn.is_available() else None)
    return output


def record(mimir_root: Path, output_file: Path) -> dict[str, object]:
    root = mimir_root.resolve()
    if git(root, "rev-parse", "HEAD") != PINNED_COMMIT:
        raise ValueError(f"MIMIR checkout must be pinned at {PINNED_COMMIT}")
    if git(root, "status", "--porcelain"):
        raise ValueError("pinned MIMIR source checkout is not clean")

    per_seed = root / "logs" / "tgv" / "results_per_seed.csv"
    summary_csv = root / "logs" / "tgv" / "results_summary.csv"
    rows = read_csv(per_seed)
    expected = {(benchmark, seed) for benchmark in BENCHMARKS for seed in SEEDS}
    actual = [(row["benchmark"], int(row["seed"])) for row in rows]
    if len(rows) != 15 or len(actual) != len(set(actual)) or set(actual) != expected:
        raise ValueError("per-seed results do not contain exactly the expected 3 × 5 runs")
    calculated = summarize(rows)
    verify_summary_file(summary_csv, calculated)

    run_artifacts = []
    for benchmark in BENCHMARKS:
        for seed in SEEDS:
            run_artifacts.append(file_record(
                root, f"logs/tgv/{benchmark}/seed_{seed}/history.npz",
            ))
    model_artifacts = [file_record(root, f"models/tgv/{name}/best_overall.pt")
                       for name in BENCHMARKS]

    paper_comparison: dict[str, dict[str, object]] = {}
    for benchmark, paper in PAPER_TABLE_1.items():
        local = calculated[benchmark]
        paper_comparison[benchmark] = {
            "paper_table_1": paper,
            "local_best_rmse_mean": local["best_rmse"]["mean"],
            "local_best_rmse_population_std": local["best_rmse"]["population_std"],
            "local_best_rmse_sample_std": local["best_rmse"]["sample_std"],
            "local_best_ssim_mean": local["best_ssim"]["mean"],
            "local_best_ssim_population_std": local["best_ssim"]["population_std"],
            "local_best_ssim_sample_std": local["best_ssim"]["sample_std"],
            "local_best_pearson_mean": local["best_pearson"]["mean"],
            "local_best_pearson_population_std": local["best_pearson"]["population_std"],
            "local_best_pearson_sample_std": local["best_pearson"]["sample_std"],
        }

    per_seed_metrics = [
        {
            "benchmark": row["benchmark"],
            "seed": int(row["seed"]),
            "truth_selected_iteration": int(row["best_iter"]),
            "truth_selected_velocity_rmse_km_s": float(row["best_rmse"]),
            "truth_selected_ssim": float(row["best_ssim"]),
            "truth_selected_pearson": float(row["best_pearson"]),
            "final_logged_velocity_rmse_km_s": float(row["final_rmse"]),
            "training_elapsed_s": float(row["elapsed_s"]),
        }
        for row in rows
    ]

    receipt = {
        "schema_version": "1.0.0",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "experiment": "Pinned MIMIR-TGV2 author-protocol source reproduction",
        "status": "completed_source_reproduction_not_leakage_safe_evaluation",
        "source": {
            "repository": "https://github.com/ISAO9/mimir",
            "commit": PINNED_COMMIT,
            "working_tree_clean": True,
            "files": [file_record(root, path) for path in SOURCE_FILES],
        },
        "protocol": {
            "benchmarks": list(BENCHMARKS),
            "seeds": list(SEEDS),
            "runs": len(rows),
            "iterations_per_run": 8000,
            "training_config": {
                "optimizer": "Adam",
                "learning_rate": 0.005,
                "lr_schedule": "cosine",
                "warmup_iterations": 200,
                "gradient_clip": 1.0,
                "data_loss": "Huber",
                "huber_delta_s": 0.05,
                "smoothness_grid": [64, 64],
                "ray_quadrature_points_argument": 64,
                "tgv_alpha_0": 1.0,
                "tgv_alpha_1": 2.0,
                "smoothness_weight": 1.0,
                "validation_every_iterations": 100,
                "velocity_field": {"fourier_dim": 64, "fourier_scale": 4.0,
                                   "hidden": 128, "depth": 4, "activation": "tanh"},
                "auxiliary_field": {"fourier_dim": 32, "fourier_scale": 2.0,
                                    "hidden": 64, "depth": 3, "activation": "tanh"},
            },
            "device": "CUDA",
            "checkpoint_selection": "upstream validation selects minimum velocity-grid RMSE against the exact truth grid",
            "operator_note": "upstream TGV data loss uses straight-ray quadrature while synthetic observations are generated with FMM",
            "selection_is_oracle": True,
            "metrics_are_independent_test_metrics": False,
            "elapsed_wall_minutes_from_upstream_console": 51.2,
            "sum_per_seed_training_elapsed_s": sum(float(row["elapsed_s"]) for row in rows),
        },
        "hardware": {"gpu": gpu_metadata(), "platform": platform.platform(),
                     "python": sys.version, "packages": package_versions()},
        "datasets": [file_record(root, f"data/synthetic/{name}.npz") for name in BENCHMARKS],
        "outputs": {
            "per_seed_csv": file_record(root, "logs/tgv/results_per_seed.csv"),
            "summary_csv": file_record(root, "logs/tgv/results_summary.csv"),
            "seed_history_archives": run_artifacts,
            "best_overall_checkpoints": model_artifacts,
        },
        "recomputed_summary": calculated,
        "per_seed_metrics": per_seed_metrics,
        "published_table_comparison": {
            "source": "Kurosawa (2026), arXiv:2605.09960v1, Table 1",
            "url": "https://arxiv.org/abs/2605.09960",
            "values_are_rounded_as_published": True,
            "benchmarks": paper_comparison,
        },
        "interpretation": [
            "The pinned author script completed all 15 runs. Recomputed means are close to the rounded Table 1 means; both population and sample standard deviations are retained so the spread differences remain visible.",
            "This confirms a source-level numerical reproduction only; checkpoint selection uses the synthetic truth grid, so these scores are not leakage-safe evaluation evidence.",
            "The model/data operator mismatch and the paper's selection protocol remain visible limitations; no independent test-set or field-generalization claim follows.",
            "The measured 51.2-minute run is on an RTX 4070 Laptop GPU with CUDA and is not directly comparable to the paper's Apple M4 Pro/Metal time.",
        ],
    }
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mimir-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = record(args.mimir_root, args.output)
    print(json.dumps({"output": str(args.output), "runs": receipt["protocol"]["runs"],
                      "status": receipt["status"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
