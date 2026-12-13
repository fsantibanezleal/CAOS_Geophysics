from __future__ import annotations

import json
import hashlib
from pathlib import Path

import pytest

from scripts.research.analyze_mimir_heldout import BENCHMARKS, SEEDS, analyze


COMMIT = "c7fb9c6a5839662ad2dd4a60869dec2dd74927a0"


def write_matrix(root: Path, *, neural: bool, omit: tuple[str, int] | None = None) -> None:
    root.mkdir()
    for case_index, benchmark in enumerate(BENCHMARKS):
        for seed_index, seed in enumerate(SEEDS):
            if omit == (benchmark, seed):
                continue
            folder = root / benchmark / f"seed_{seed}"
            folder.mkdir(parents=True)
            row = {
                "benchmark": benchmark,
                "seed": seed,
                "train_sources": 11,
                "validation_sources": 6,
                "test_sources": 6,
                "train_rays": 144,
                "validation_rays": 72,
                "test_rays": 72,
                "elapsed_s": 10.0 + seed_index,
                "host_peak_rss_bytes": 1000 + seed_index,
                "post_selection_velocity_rmse_km_s": 0.2 + 0.01 * seed_index,
                "selected_iteration": 10 + seed_index,
            }
            if neural:
                row.update({
                    "post_selection_eikonal_test_tt_rmse_s": 0.11 + 0.01 * seed_index,
                    "final_test_tt_rmse_s": 0.12 + 0.01 * seed_index,
                    "gpu_peak_allocated_bytes": 100 + seed_index,
                    "gpu_peak_reserved_bytes": 200 + seed_index,
                })
                name = "heldout_metrics.json"
            else:
                row.update({"test_tt_rmse_s": 0.22 + 0.01 * seed_index})
                name = "metrics.json"
            (folder / name).write_text(json.dumps(row), encoding="utf-8")
    results_path = root / "results.csv"
    results_path.write_text("benchmark,seed\\n", encoding="utf-8")
    manifest = {
        "mimir_commit": COMMIT,
        "benchmarks": list(BENCHMARKS),
        "seeds": list(SEEDS),
        "source_data_sha256": {name: f"sha-{name}" for name in BENCHMARKS},
        "split_seed_offset": 99173,
        "validation_fraction": 0.25,
        "test_fraction": 0.25,
        "results_sha256": hashlib.sha256(results_path.read_bytes()).hexdigest(),
        "runner_sha256": "synthetic-test-runner" if not neural else None,
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_paired_analysis_rejects_incomplete_matrix(tmp_path: Path) -> None:
    neural, classical = tmp_path / "neural", tmp_path / "classical"
    write_matrix(neural, neural=True, omit=(BENCHMARKS[0], SEEDS[0]))
    write_matrix(classical, neural=False)

    with pytest.raises(ValueError, match="incomplete matrix"):
        analyze(neural, classical, tmp_path / "out")


def test_paired_analysis_writes_matched_descriptive_receipt(tmp_path: Path) -> None:
    neural, classical, output = tmp_path / "neural", tmp_path / "classical", tmp_path / "out"
    write_matrix(neural, neural=True)
    write_matrix(classical, neural=False)

    result = analyze(neural, classical, output)

    assert result["status"] == "complete_descriptive_paired_analysis_not_product_acceptance"
    assert len(result["benchmarks"]) == 3
    first = result["benchmarks"][BENCHMARKS[0]]["metrics"]["independent_fmm_test_tt_rmse_s"]
    assert first["paired"]["ratio_of_means"] == pytest.approx(0.13 / 0.24)
    assert first["paired"]["seed_count"] == len(SEEDS)
    assert (output / "paired-analysis.json").is_file()
    assert "not product M12 acceptance" in (output / "paired-analysis.md").read_text(encoding="utf-8")


def test_paired_analysis_rejects_different_split_sizes(tmp_path: Path) -> None:
    neural, classical = tmp_path / "neural", tmp_path / "classical"
    write_matrix(neural, neural=True)
    write_matrix(classical, neural=False)
    metrics_path = classical / BENCHMARKS[0] / f"seed_{SEEDS[0]}" / "metrics.json"
    row = json.loads(metrics_path.read_text(encoding="utf-8"))
    row["test_sources"] = 5
    metrics_path.write_text(json.dumps(row), encoding="utf-8")

    with pytest.raises(ValueError, match="split size mismatch"):
        analyze(neural, classical, tmp_path / "out")
