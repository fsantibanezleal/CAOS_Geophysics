"""Adversarial M03 contract checks on authored inputs and bounded source controls."""
from __future__ import annotations

import gzip
import hashlib
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))

import magnetic_processing
from magnetic_amargosa import select_tracks
from magnetic_amargosa_full import AmargosaArchiveError, FIELDS, _parse_row, audit_and_select
from magnetic_continuation import ContinuationError, process_grid_result, upward_continue
from magnetic_processing import MagneticProcessingError, process, read_csv


MAP = {"easting": "E", "northing": "N", "value": "field", "line_id": "line",
       "line_role": "role", "sensor_height_m": "height", "sample_order": "order"}


def _request(*, outlier: bool = False, duplicate: bool = False, tie_offset: float | None = None) -> dict:
    rows = []
    for line_index, easting in enumerate((0.0, 100.0, 200.0, 300.0, 400.0)):
        for order, northing in enumerate(np.arange(0.0, 100.0, 10.0)):
            height = 120.0 + 0.02 * northing
            if outlier and line_index == 2 and order == 3:
                height += 15.0
            rows.append({"E": easting, "N": northing,
                         "field": 50_000 + 0.3 * easting - 0.15 * northing,
                         "line": f"F{line_index}", "role": "flight",
                         "height": height, "order": order})
    if duplicate:
        repeated = dict(rows[0])
        repeated["line"] = "F4"
        repeated["order"] = 10
        rows.append(repeated)
    if tie_offset is not None:
        rows.extend({"E": easting, "N": 50.0,
                     "field": 50_000 + 0.3 * easting - 0.15 * 50 + tie_offset,
                     "line": "T0", "role": "tie", "height": 121.0, "order": index}
                    for index, easting in enumerate(np.arange(0.0, 401.0, 50.0)))
    return {
        "schema": "magnetic-flightline-process-request-1",
        "source": {"source_id": "adversarial-m03", "sha256": hashlib.sha256(b"source").hexdigest(),
                   "citation": "Authored analytic test", "rights_decision": "local-test-only",
                   "processing_state": "synthetic total-field anomaly", "value_quantity": "total-field anomaly",
                   "value_unit": "nT", "sensor_height_reference": "above ground"},
        "frame": {"crs": "local projected metric control", "coordinates_are_projected": True,
                  "linear_unit": "m"},
        "mapping": MAP,
        "settings": {"grid_spacing_m": 10.0, "holdout_fraction": 0.2, "seed": "M03-adversarial-v1"},
        "rows": rows,
    }


def test_adversarial_csv_mapping_is_not_inferred(tmp_path):
    source = tmp_path / "survey.csv"
    source.write_text("E,N,field,line,role,height,order\n0,0,1,F0,flight,10,0\n", encoding="utf-8")
    incomplete = {"easting": "missing_easting"}
    with pytest.raises(MagneticProcessingError, match="mapped columns"):
        read_csv(source, field_map=incomplete, source_metadata={}, frame={}, settings={})


def test_adversarial_incomplete_physical_provenance_is_refused():
    request = _request()
    del request["source"]["sensor_height_reference"]
    with pytest.raises(MagneticProcessingError, match="source"):
        process(request)


def test_adversarial_height_flag_does_not_delete_or_correct_sample():
    request = _request(outlier=True)
    result = process(request)
    line = next(item for item in result["geometry_qc"]["lines"] if item["line_id"] == "F2")
    assert line["sensor_height_m"]["qc_outlier_rows"] == [3]
    assert len(result["survey_samples"]) == len(request["rows"])
    assert result["survey_samples"][23]["sensor_height_m"] == 135.6
    assert result["claims"]["corrections_applied"] == []


def test_adversarial_split_never_leaks_samples_or_ties():
    result = process(_request(tie_offset=7.0))
    split = result["split"]
    fit, held = set(split["fit_line_ids"]), set(split["holdout_line_ids"])
    assert fit.isdisjoint(held)
    assert split["tie_lines_used_for_fit"] is False
    assert all((sample["line_id"] in fit) != (sample["line_id"] in held)
               for sample in result["survey_samples"] if sample["role"] == "flight")
    assert all(sample["line_id"] not in fit | held for sample in result["survey_samples"]
               if sample["role"] == "tie")


def test_adversarial_unsupported_holdout_is_not_scored_as_zero(monkeypatch):
    class NoSupport:
        def __init__(self, *_args, **_kwargs):
            pass

        def __call__(self, *coordinates):
            shape = np.broadcast_shapes(*(np.shape(axis) for axis in coordinates)) if len(coordinates) == 2 else np.shape(coordinates[0])[:-1]
            return np.full(shape, np.nan)

    monkeypatch.setattr(magnetic_processing, "LinearNDInterpolator", NoSupport)
    result = process(_request())
    score = result["heldout_interpolation"]
    assert score["heldout_row_count"] > 0
    assert score["supported_heldout_row_count"] == 0
    assert score["coverage_fraction"] == 0.0
    assert score["mae"] is None and score["rmse"] is None


def test_adversarial_grid_keeps_unsupported_cells_masked(monkeypatch):
    class NoSupport:
        def __init__(self, *_args, **_kwargs):
            pass

        def __call__(self, *coordinates):
            shape = np.broadcast_shapes(*(np.shape(axis) for axis in coordinates)) if len(coordinates) == 2 else np.shape(coordinates[0])[:-1]
            return np.full(shape, np.nan)

    monkeypatch.setattr(magnetic_processing, "LinearNDInterpolator", NoSupport)
    grid = process(_request())["grid"]
    assert not any(any(row) for row in grid["support_mask"])
    assert all(value == 0.0 for row in grid["values"] for value in row)
    assert grid["unsupported_value_encoding"] == "zero plus false support mask"


def test_adversarial_duplicate_fit_coordinates_are_rejected():
    with pytest.raises(MagneticProcessingError, match="duplicate training coordinates"):
        process(_request(duplicate=True))


def test_adversarial_processing_result_keeps_acceptance_claims_false():
    result = process(_request())
    assert result["claims"]["corrections_applied"] == []
    assert result["claims"]["provider_grid_comparison"] is False
    assert result["claims"]["inverse_model"] is False
    assert result["claims"]["scientific_release_accepted"] is False


def test_adversarial_tie_offset_is_diagnostic_only():
    result = process(_request(tie_offset=7.0))
    crossover = result["geometry_qc"]["crossover_interpolation_qc"]
    assert crossover["intersection_count"] > 0
    assert crossover["mean_signed_difference"] == pytest.approx(-7.0, abs=1e-10)
    assert result["claims"]["corrections_applied"] == []
    assert result["split"]["tie_lines_used_for_fit"] is False


def test_adversarial_continuation_refuses_unsupported_cells():
    values = np.ones((8, 8), dtype=np.float64)
    support = np.ones((8, 8), dtype=bool)
    support[2, 3] = False
    with pytest.raises(ContinuationError, match="complete true support mask"):
        upward_continue(values, spacing_easting_m=25.0, spacing_northing_m=25.0,
                        height_m=100.0, support_mask=support)


def test_adversarial_continuation_accepts_v2_and_binds_survey_samples():
    x = np.arange(9, dtype=float) * 25.0
    y = np.arange(8, dtype=float) * 40.0
    xx, yy = np.meshgrid(x, y, indexing="xy")
    artifact = {
        "schema": "magnetic-flightline-process-result-2",
        "source": {"source_id": "v2-adversarial", "sha256": "e" * 64},
        "configuration": {"value_unit": "nT"},
        "survey_samples": [{"row": 0, "line_id": "F01", "easting_m": 250.0,
                            "northing_m": 320.0, "value": 51000.0, "sensor_height_m": 115.0}],
        "grid": {"x_easting_m": x.tolist(), "y_northing_m": y.tolist(),
                 "values": (100 + 0.01 * xx - 0.02 * yy).tolist(),
                 "support_mask": np.ones((len(y), len(x)), dtype=bool).tolist()},
    }
    result = process_grid_result(artifact, height_m=250.0)
    mutated = {**artifact, "survey_samples": [{**artifact["survey_samples"][0], "row": 1}]}
    changed = process_grid_result(mutated, height_m=250.0)
    assert result["parent_result_sha256"] != changed["parent_result_sha256"]
    assert result["value_unit"] == "nT"


def test_adversarial_browser_lane_stays_local_and_bounded():
    worker = (ROOT / "frontend/src/workers/magnetic-local.worker.ts").read_text(encoding="utf-8")
    api = (ROOT / "frontend/src/api/magnetic-local.ts").read_text(encoding="utf-8")
    component = (ROOT / "frontend/src/components/MagneticLocalWorkbench.tsx").read_text(encoding="utf-8")
    assert "runPythonAsync" in worker and "magnetic_processing.py" in worker
    assert "16 * 1024 * 1024" in worker and "25_000" in worker and "100_000" in worker
    assert "AbortSignal" in api and "worker.terminate()" in api
    assert "file.arrayBuffer()" in api and "fetch(" not in api
    assert "runMagneticLocal(file" in component


def test_adversarial_view_preserves_mask_and_provenance():
    component = (ROOT / "frontend/src/components/MagneticLocalWorkbench.tsx").read_text(encoding="utf-8")
    geometry = (ROOT / "frontend/src/components/MagneticSurveyGeometry.tsx").read_text(encoding="utf-8")
    assert "grid.support_mask" in component and "Unsupported grid cells" in component
    assert "source_record_index" in geometry or "sample_order" in geometry
    assert "Export result and provenance JSON" in component
    assert "scientific_release_accepted" not in component or "false" in component.lower()


def _fixed_width_record(line_id: str = "100SE") -> bytes:
    values = {
        "line_id": line_id, "longitude_nad27_deg": -116.440466, "latitude_nad27_deg": 36.913306,
        "easting_nad27_utm11_m": 549843.0, "northing_nad27_utm11_m": 4085198.4,
        "fiducial_s": 60489.0, "year_julian_day": "99248", "utc_hhmmss": "164809",
        "radar_clearance_reported_m": 383.3, "barometric_height_reported_m": 1886.4,
        "gps_elevation_msl_reported_m": 1987.5, "ground_magnetic_igrf_corrected_nT": 50012.21,
        "remote_magnetic_igrf_corrected_nT": 49860.47, "uncorrected_tmi_nT": 50425.87,
        "diurnally_corrected_tmi_nT": 50620.66, "igrf_removed_tmi_nT": 2.88, "levelled_tmi_nT": 3.12,
    }
    raw = bytearray(b" " * 150)
    for name, (start, end) in FIELDS.items():
        value = values[name]
        encoded = value.encode("ascii") if isinstance(value, str) else f"{value:.2f}".encode("ascii")
        raw[start:end] = encoded.rjust(end - start)
    raw[0:8] = line_id.encode("ascii").ljust(8)
    return bytes(raw)


def test_adversarial_amargosa_archive_pins_bytes_and_fixed_width(tmp_path):
    row = _fixed_width_record()
    assert _parse_row(row, 1)["levelled_tmi_nT"] == 3.12
    with pytest.raises(AmargosaArchiveError, match="expected 150 bytes"):
        _parse_row(row[:-1], 1)
    expanded = row + b"\n"
    source = tmp_path / "archive.gz"
    compressed = gzip.compress(expanded, mtime=0)
    source.write_bytes(compressed)
    record = {"source_id": "usgs-amargosa-full-1999-local", "format": "usgs-amargosa-150byte-gz",
              "rights_decision": "provider-link-only", "citation": "adversarial fixture",
              "expected_bytes": len(compressed), "sha256": "0" * 64,
              "expanded_bytes": len(expanded), "record_count": 1}
    with pytest.raises(AmargosaArchiveError, match="SHA-256"):
        audit_and_select(source, record)


def test_adversarial_track_clustering_preserves_source_membership():
    easting, northing, line_ids, heights, values, indices = [], [], [], [], [], []
    source_index = 1
    for line, y in enumerate((0.0, 50.0, 100.0, 150.0)):
        for x in (0.0, 50.0, 100.0, 150.0, 200.0):
            easting.append(x); northing.append(y); line_ids.append(f"F{line}")
            heights.append(150.0); values.append(0.3 * x - 0.15 * y); indices.append(source_index)
            source_index += 1
    for x in (25.0, 75.0):
        easting.append(x); northing.append(1.0); line_ids.append("F0-short")
        heights.append(150.0); values.append(0.3 * x - 0.15); indices.append(source_index)
        source_index += 1
    data = {"easting_m": np.asarray(easting), "northing_m": np.asarray(northing),
            "line_ids": line_ids, "radar_height_m": np.asarray(heights),
            "levelled_anomaly_nT": np.asarray(values), "source_record_indices": indices}
    rows, manifest = select_tracks(data, bounds=(-1, 251, -1, 251), flight_cluster_m=10, tie_cluster_m=10)
    track = next(item for item in manifest["tracks"] if item["track_id"] == "F001")
    assert track["source_segment_ids_in_cluster"] == ["F0", "F0-short"]
    assert track["discarded_segment_ids"] == ["F0-short"]
    assert all(row["source_record_index"] in indices for row in rows)
    assert len({row["source_record_index"] for row in rows}) == len(rows)
    assert manifest["selected_row_count"] == 20
