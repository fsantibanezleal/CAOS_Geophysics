from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pytest

from magnetic_profile_msw import synthesize_contact_analytic_signal
from magnetic_profile_msw_cli import ProfileExportError, run


def _write_profile(
    path: Path, *, sample_count: int = 201, gap_index: int | None = None,
    duplicate_index: int | None = None,
) -> None:
    x = np.linspace(0.0, 10_000.0, sample_count)
    signal = synthesize_contact_analytic_signal(
        x, ((2_500.0, 500.0, 5.0 + 2.0j), (7_500.0, 850.0, -3.0 + 4.0j))
    )
    with path.open("w", encoding="utf-8", newline="") as stream:
        for key, value in {
            "schema": "inverse-earth.frenchman-flat-1d-analytic-signal/v1",
            "source_sha256": "a" * 64,
            "source_profile_line_id": "synthetic-control",
            "source_profile_gzip_sha256": "b" * 64,
            "source_profile_decoded_sha256": "c" * 64,
            "source_channel": "Diurnal_nT (provider-defined observed minus base anomaly)",
            "continuation_height_m": "0",
        }.items():
            stream.write(f"# {key}: {value}\n")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("distance_m", "analytic_signal_amplitude_nT_per_m",
                         "horizontal_derivative_nT_per_m", "vertical_derivative_nT_per_m"))
        for index, (distance, value) in enumerate(zip(x, signal)):
            if duplicate_index == index:
                distance = x[index - 1]
            row = (distance, abs(value), value.imag, -value.real)
            if gap_index == index:
                row = (distance, "", "", "")
            writer.writerow(row)


def test_cli_scans_the_provenance_bound_export_and_writes_reproducible_roots(tmp_path: Path) -> None:
    source, output = tmp_path / "signal.csv", tmp_path / "roots.csv"
    _write_profile(source)

    result = run(source, output, source_count=2, stride=2)

    assert result["attempted_windows"] == 80
    assert result["accepted_windows"] + result["rejected_windows"] == 80
    assert result["positive_depth_candidate_roots"] > 0
    assert result["source_profile_line_id"] == "synthetic-control"
    assert result["candidate_roots_are_unclustered"] is True
    lines = output.read_text(encoding="utf-8").splitlines()
    assert "# schema: inverse-earth.frenchman-flat-msw-contact-candidates/v1" in lines
    assert any(line.startswith("# input_file_sha256: ") for line in lines)
    assert lines[-1].count(",") == 3


def test_adversarial_cli_refuses_existing_output_without_force(tmp_path: Path) -> None:
    source, output = tmp_path / "signal.csv", tmp_path / "roots.csv"
    _write_profile(source)
    run(source, output, source_count=2, stride=2)
    original = output.read_bytes()

    with pytest.raises(ProfileExportError, match="Output exists"):
        run(source, output, source_count=2, stride=2)
    assert output.read_bytes() == original


def test_adversarial_cli_excludes_both_duplicate_rows_and_reports_short_segments(tmp_path: Path) -> None:
    source, output = tmp_path / "signal.csv", tmp_path / "roots.csv"
    _write_profile(source, sample_count=500, gap_index=50, duplicate_index=100)

    result = run(source, output, source_count=2, stride=16)

    assert result["supported_input_samples"] == 497
    assert result["short_segments_skipped"] == 2
    assert result["attempted_windows"] == 4


def test_adversarial_cli_rejects_wrong_source_schema_before_solving(tmp_path: Path) -> None:
    source = tmp_path / "unbound.csv"
    source.write_text("distance_m,field_nT\n0,1\n1,2\n", encoding="utf-8")

    with pytest.raises(ProfileExportError, match="supported app analytic-signal export"):
        run(source, tmp_path / "roots.csv", source_count=1, stride=16)


def test_cli_supports_report_window_and_writes_source_bound_cluster_companion(tmp_path: Path) -> None:
    source, roots, clusters = tmp_path / "signal.csv", tmp_path / "roots.csv", tmp_path / "clusters.csv"
    _write_profile(source)

    result = run(source, roots, source_count=2, stride=1, window_samples=175,
                 clusters_output_path=clusters)

    assert result["sample_count_per_window"] == 175
    assert result["attempted_windows"] == 27
    assert result["cluster_radius_fraction"] == 0.15
    assert result["cluster_minimum_population"] == 5
    assert result["cluster_count_all_populations"] > 0
    assert result["positive_depth_candidate_roots"] > 0
    cluster_text = clusters.read_text(encoding="utf-8")
    assert "source_sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" in cluster_text
    assert "0.15 * min(depth_i, depth_j)" in cluster_text
    assert "minimum_population: 5" in cluster_text
    assert "retained_by_minimum" in cluster_text


def test_cli_refuses_partial_pair_when_cluster_output_exists(tmp_path: Path) -> None:
    source, roots, clusters = tmp_path / "signal.csv", tmp_path / "roots.csv", tmp_path / "clusters.csv"
    _write_profile(source)
    clusters.write_text("preserve this existing artifact\n", encoding="utf-8")

    with pytest.raises(ProfileExportError, match="partial output set"):
        run(source, roots, source_count=2, stride=1, window_samples=175,
            clusters_output_path=clusters)

    assert not roots.exists()
    assert clusters.read_text(encoding="utf-8") == "preserve this existing artifact\n"
