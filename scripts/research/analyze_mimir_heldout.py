"""Fail-closed, paired analysis of the MIMIR and classical held-out matrices.

The primary comparisons use the same synthetic truth, noise seed, complete-source
split, test observations, and independent FMM test operator. Straight-ray MIMIR
loss is retained as a diagnostic only. Results are descriptive and do not by
themselves satisfy product M12 acceptance or establish field generalization.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np

BENCHMARKS = ("gaussian_anomaly", "layered", "curvefault_lookalike")
SEEDS = tuple(20260507 + 17 * i for i in range(5))
METRICS = {
    "independent_fmm_test_tt_rmse_s": (
        "post_selection_eikonal_test_tt_rmse_s", "test_tt_rmse_s",
    ),
    "post_selection_velocity_rmse_km_s": (
        "post_selection_velocity_rmse_km_s", "post_selection_velocity_rmse_km_s",
    ),
}


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_matrix(root: Path, filename: str) -> tuple[dict[tuple[str, int], dict[str, Any]], dict[str, Any]]:
    manifest = _read_json(root / "manifest.json")
    if manifest.get("mimir_commit") != "c7fb9c6a5839662ad2dd4a60869dec2dd74927a0":
        raise ValueError(f"unexpected MIMIR revision in {root}")
    results_path = root / "results.csv"
    expected_results_sha = manifest.get("results_sha256")
    if expected_results_sha is not None and _sha256(results_path) != expected_results_sha:
        raise ValueError(f"results.csv hash mismatch in {root}")
    expected = {(case, seed) for case in BENCHMARKS for seed in SEEDS}
    rows: dict[tuple[str, int], dict[str, Any]] = {}
    for path in root.glob(f"*/seed_*/{filename}"):
        row = _read_json(path)
        key = (str(row.get("benchmark", path.parent.parent.name)), int(row["seed"]))
        if key not in expected or key in rows:
            raise ValueError(f"unexpected or duplicate case/seed row {key} in {root}")
        rows[key] = row
    if set(rows) != expected:
        missing = sorted(expected - set(rows))
        extra = sorted(set(rows) - expected)
        raise ValueError(f"incomplete matrix {root}: missing={missing}, extra={extra}")
    if tuple(manifest.get("benchmarks", ())) != BENCHMARKS:
        raise ValueError(f"unexpected benchmark order in {root}")
    if tuple(manifest.get("seeds", ())) != SEEDS:
        raise ValueError(f"unexpected seed order in {root}")
    return rows, manifest


def _bootstrap_ratio(values_a: np.ndarray, values_b: np.ndarray, *, seed: int,
                     replicates: int = 50_000) -> dict[str, float]:
    """Percentile interval for the paired ratio of arithmetic means; descriptive at n=5."""
    if values_a.shape != values_b.shape or values_a.ndim != 1 or not len(values_a):
        raise ValueError("paired metric vectors must be non-empty and have equal shape")
    if not np.isfinite(values_a).all() or not np.isfinite(values_b).all():
        raise ValueError("paired metric vectors must be finite")
    if np.any(values_a < 0) or np.any(values_b <= 0):
        raise ValueError("ratios require a nonnegative numerator and positive denominator")
    ratio = float(values_a.mean() / values_b.mean())
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(values_a), size=(replicates, len(values_a)))
    denominators = values_b[indices].mean(axis=1)
    numerators = values_a[indices].mean(axis=1)
    samples = numerators / denominators
    low, high = np.quantile(samples, (0.025, 0.975))
    return {
        "ratio_of_means": ratio,
        "paired_mean_difference": float(np.mean(values_a - values_b)),
        "paired_difference_sd": float(np.std(values_a - values_b, ddof=1)),
        "bootstrap_percentile_95_low": float(low),
        "bootstrap_percentile_95_high": float(high),
        "bootstrap_replicates": replicates,
        "seed_count": int(len(values_a)),
    }


def analyze(neural_root: Path, classical_root: Path, output: Path) -> dict[str, Any]:
    neural, neural_manifest = _load_matrix(neural_root, "heldout_metrics.json")
    classical, classical_manifest = _load_matrix(classical_root, "metrics.json")
    if neural_manifest.get("source_data_sha256") != classical_manifest.get("source_data_sha256"):
        raise ValueError("source-data hashes differ between matrices")
    if neural_manifest.get("split_seed_offset") != classical_manifest.get("split_seed_offset"):
        raise ValueError("source-group split seed offsets differ")
    if neural_manifest.get("validation_fraction") != classical_manifest.get("validation_fraction"):
        raise ValueError("validation fractions differ")
    if neural_manifest.get("test_fraction") != classical_manifest.get("test_fraction"):
        raise ValueError("test fractions differ")
    neural_split_hash = neural_manifest.get("split_algorithm_sha256")
    classical_split_hash = classical_manifest.get("split_algorithm_sha256")
    if not neural_split_hash or neural_split_hash != classical_split_hash:
        raise ValueError("source-group split algorithm hashes are absent or differ")
    for key in neural:
        a, b = neural[key], classical[key]
        for field in ("train_sources", "validation_sources", "test_sources",
                      "train_rays", "validation_rays", "test_rays"):
            if a[field] != b[field]:
                raise ValueError(f"split size mismatch for {key}: {field}")

    report: dict[str, Any] = {
        "status": "complete_descriptive_paired_analysis_not_product_acceptance",
        "source": {
            "mimir_commit": neural_manifest["mimir_commit"],
            "neural_product_commit": neural_manifest.get("product_commit"),
            "classical_product_commit": classical_manifest.get("product_commit"),
            "neural_runner_sha256": neural_manifest.get("runner_sha256"),
            "classical_runner_sha256": classical_manifest.get("runner_sha256"),
            "split_algorithm_sha256": neural_split_hash,
            "neural_manifest_sha256": _sha256(neural_root / "manifest.json"),
            "classical_manifest_sha256": _sha256(classical_root / "manifest.json"),
            "neural_results_sha256": neural_manifest.get("results_sha256"),
            "classical_results_sha256": classical_manifest.get("results_sha256"),
        },
        "protocol": {
            "benchmarks": list(BENCHMARKS), "seeds": list(SEEDS),
            "n_per_benchmark": len(SEEDS),
            "pairing": "same benchmark and seed; source-group split sizes and split-seed settings must match",
            "primary_metrics": list(METRICS),
            "interval": "paired-seed bootstrap percentile interval for ratio of arithmetic means; descriptive with five seeds, not a significance claim",
            "mimir_selection": "observation-only validation travel-time RMSE; no truth supplied to checkpoint selection",
            "classical_selection": "observation-only validation travel-time RMSE; fixed upstream CLI damping and smoothing defaults",
            "test_operator": "independent pinned scikit-fmm eikonal prediction for both inferred models",
            "truth_usage": "synthetic velocity errors and truth-grid FMM diagnostics are post-selection diagnostics only",
        },
        "benchmarks": {},
    }
    for case_index, case in enumerate(BENCHMARKS):
        case_report: dict[str, Any] = {"n": len(SEEDS), "metrics": {}, "seed_rows": []}
        for metric_index, (metric, fields) in enumerate(METRICS.items()):
            values_n = np.array([float(neural[(case, seed)][fields[0]]) for seed in SEEDS])
            values_c = np.array([float(classical[(case, seed)][fields[1]]) for seed in SEEDS])
            case_report["metrics"][metric] = {
                "mimir": {"mean": float(values_n.mean()), "sd_population": float(values_n.std()),
                          "sd_sample": float(values_n.std(ddof=1))},
                "classical": {"mean": float(values_c.mean()), "sd_population": float(values_c.std()),
                              "sd_sample": float(values_c.std(ddof=1))},
                "paired": _bootstrap_ratio(values_n, values_c,
                                           seed=20261213 + 100 * case_index + metric_index),
            }
        for seed in SEEDS:
            nrow, crow = neural[(case, seed)], classical[(case, seed)]
            case_report["seed_rows"].append({
                "seed": seed,
                "mimir_test_fmm_rmse_s": nrow["post_selection_eikonal_test_tt_rmse_s"],
                "classical_test_fmm_rmse_s": crow["test_tt_rmse_s"],
                "mimir_velocity_rmse_km_s": nrow["post_selection_velocity_rmse_km_s"],
                "classical_velocity_rmse_km_s": crow["post_selection_velocity_rmse_km_s"],
                "mimir_straight_ray_test_rmse_s_diagnostic": nrow["final_test_tt_rmse_s"],
                "mimir_selected_iteration": nrow["selected_iteration"],
                "classical_selected_iteration": crow["selected_iteration"],
                "mimir_elapsed_s": nrow["elapsed_s"],
                "classical_elapsed_s": crow["elapsed_s"],
                "mimir_host_peak_rss_bytes": nrow["host_peak_rss_bytes"],
                "classical_host_peak_rss_bytes": crow["host_peak_rss_bytes"],
                "mimir_gpu_peak_allocated_bytes": nrow["gpu_peak_allocated_bytes"],
                "mimir_gpu_peak_reserved_bytes": nrow["gpu_peak_reserved_bytes"],
            })
        case_report["resource_summary"] = {
            method: {
                "elapsed_s_median": float(np.median([row[f"{method}_elapsed_s"] for row in case_report["seed_rows"]])),
                "host_peak_rss_bytes_max": max(row[f"{method}_host_peak_rss_bytes"] for row in case_report["seed_rows"]),
            }
            for method in ("mimir", "classical")
        }
        case_report["resource_summary"]["mimir"].update({
            "gpu_peak_allocated_bytes_max": max(row["mimir_gpu_peak_allocated_bytes"] for row in case_report["seed_rows"]),
            "gpu_peak_reserved_bytes_max": max(row["mimir_gpu_peak_reserved_bytes"] for row in case_report["seed_rows"]),
        })
        report["benchmarks"][case] = case_report

    output.mkdir(parents=True, exist_ok=False)
    json_path = output / "paired-analysis.json"
    json_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    lines = [
        "# MIMIR-TGV² and pinned classical control: held-out comparison",
        "",
        "**Status:** descriptive paired analysis; not product M12 acceptance or field validation.",
        "",
        "All comparisons use identical benchmark/seed IDs, held-out source-group sizes, synthetic observations, and an independent FMM test operator. Five seeds per benchmark make the bootstrap intervals descriptive and imprecise; they are not significance tests. The MIMIR straight-ray test score is shown separately because it is not operator-matched to the observations.",
        "",
        f"Neural manifest SHA-256: `{report['source']['neural_manifest_sha256']}`  ",
        f"Classical manifest SHA-256: `{report['source']['classical_manifest_sha256']}`",
    ]
    for case, result in report["benchmarks"].items():
        lines += ["", f"## {case}", "", "| Metric | MIMIR mean ± SD | Classical mean ± SD | Ratio of means (MIMIR / classical) | Paired bootstrap 95% interval |", "|---|---:|---:|---:|---:|"]
        for metric, vals in result["metrics"].items():
            n, c, p = vals["mimir"], vals["classical"], vals["paired"]
            lines.append(f"| {metric} | {n['mean']:.6g} ± {n['sd_sample']:.3g} | {c['mean']:.6g} ± {c['sd_sample']:.3g} | {p['ratio_of_means']:.4f} | [{p['bootstrap_percentile_95_low']:.4f}, {p['bootstrap_percentile_95_high']:.4f}] |")
        lines += ["", "Seed-level predictions, selections, runtime and memory are in `paired-analysis.json`."]
    lines += ["", "Truth-derived model errors are post-selection synthetic diagnostics. The neural straight-ray loss is not treated as the primary common-operator comparison. No advantage is claimed unless the declared product gates and independent review support it.", ""]
    (output / "paired-analysis.md").write_text("\n".join(lines), encoding="utf-8")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--neural-root", type=Path, required=True)
    parser.add_argument("--classical-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    analyze(args.neural_root.resolve(), args.classical_root.resolve(), args.output.resolve())
    print(f"Paired analysis written to {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
