"""Strict, write-once tests for the full USGS Amargosa 1999 line archive."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from magnetic_amargosa_full import (
    AmargosaArchiveError,
    CHANNELS,
    FIELDS,
    _parse_row,
    _write_selection,
    audit_and_select,
    process_m03,
)


def _row(*, easting=549_843.0, northing=4_085_198.4, line_id="100SE", levelled=3.12):
    values = {
        "line_id": line_id,
        "longitude_nad27_deg": -116.440466,
        "latitude_nad27_deg": 36.913306,
        "easting_nad27_utm11_m": easting,
        "northing_nad27_utm11_m": northing,
        "fiducial_s": 60489.0,
        "year_julian_day": "99248",
        "utc_hhmmss": "164809",
        "radar_clearance_reported_m": 383.3,
        "barometric_height_reported_m": 1886.4,
        "gps_elevation_msl_reported_m": 1987.5,
        "ground_magnetic_igrf_corrected_nT": 50012.21,
        "remote_magnetic_igrf_corrected_nT": 49860.47,
        "uncorrected_tmi_nT": 50425.87,
        "diurnally_corrected_tmi_nT": 50620.66,
        "igrf_removed_tmi_nT": 2.88,
        "levelled_tmi_nT": levelled,
    }
    raw = bytearray(b" " * 150)
    for name, (start, end) in FIELDS.items():
        value = values[name]
        encoded = value.encode("ascii") if isinstance(value, str) else f"{value:.2f}".encode("ascii")
        if len(encoded) > end - start:
            raise AssertionError(f"fixture value does not fit {name}")
        raw[start:end] = encoded.rjust(end - start)
    raw[0:8] = line_id.encode("ascii").ljust(8)
    return bytes(raw)


def _pinned_archive(tmp_path: Path, rows: list[bytes]):
    expanded = b"".join(row + b"\n" for row in rows)
    compressed = gzip.compress(expanded, mtime=0)
    path = tmp_path / "amar_xyz.gz"
    path.write_bytes(compressed)
    record = {
        "source_id": "usgs-amargosa-full-1999-local",
        "format": "usgs-amargosa-150byte-gz",
        "rights_decision": "provider-link-only",
        "citation": "Local synthetic fixed-width control fixture",
        "expected_bytes": len(compressed),
        "sha256": hashlib.sha256(compressed).hexdigest(),
        "expanded_bytes": len(expanded),
        "record_count": len(rows),
    }
    return path, record


def test_parser_retains_declared_channels_and_clock_fields():
    parsed = _parse_row(_row(), 1)
    assert parsed["line_id"] == "100SE"
    assert parsed["year_julian_day"] == "99248"
    assert parsed["utc_hhmmss"] == "164809"
    assert parsed["easting_nad27_utm11_m"] == 549_843.0
    assert parsed["gps_elevation_msl_reported_m"] == 1987.5
    assert parsed["levelled_tmi_nT"] == 3.12
    assert set(CHANNELS) <= set(parsed)


def test_remote_station_unavailable_marker_is_preserved_as_missing():
    raw = bytearray(_row())
    raw[101:110] = b"        *"
    parsed = _parse_row(bytes(raw), 3)
    assert parsed["remote_magnetic_igrf_corrected_nT"] is None
    assert parsed["remote_magnetic_igrf_corrected_missing"] is True


def test_full_archive_scan_selects_half_open_window_without_reinterpreting_height(tmp_path):
    path, record = _pinned_archive(tmp_path, [
        _row(), _row(easting=549_844.0, line_id="100SE"),
        _row(easting=549_845.0, line_id="100SE"),
    ])
    summary, selected = audit_and_select(
        path, record, bounds=(549_843.0, 549_845.0, 4_085_000.0, 4_086_000.0),
        channel="igrf_removed_tmi_nT",
    )
    assert summary["record_count"] == 3
    assert summary["selected_record_count"] == 2
    assert [row["source_record_index"] for row in selected] == [1, 2]
    assert [row["igrf_removed_tmi_nT"] for row in selected] == [2.88, 2.88]
    assert summary["sensor_elevation_msl"] is None
    assert summary["m04_inversion_eligible"] is False
    assert summary["rights_decision"] == "provider-link-only"
    assert summary["redistribution_allowed"] is False


@pytest.mark.parametrize("mutation, message", [
    (lambda raw: raw[:-1], "expected 150 bytes"),
    (lambda raw: raw[:146] + b"BAD!", "reserved columns"),
    (lambda raw: raw[:58] + b"99A48 " + raw[64:], "YYDDD date"),
    (lambda raw: raw[:58] + b"00248 " + raw[64:], "valid 1999 YYDDD"),
    (lambda raw: raw[:64] + b"256099 " + raw[71:], "UTC HHMMSS"),
    (lambda raw: raw[:30] + b"  99x9999" + raw[39:], "not an ASCII number"),
    (lambda raw: raw[:101] + b"   *     " + raw[110:], "not an ASCII number"),
])
def test_parser_rejects_malformed_fixed_width_records(mutation, message):
    with pytest.raises(AmargosaArchiveError, match=message):
        _parse_row(mutation(_row()), 7)


def test_source_identity_hash_and_expanded_counts_fail_closed(tmp_path):
    path, record = _pinned_archive(tmp_path, [_row()])
    altered = dict(record, sha256="0" * 64)
    with pytest.raises(AmargosaArchiveError, match="SHA-256"):
        audit_and_select(path, altered)
    altered = dict(record, record_count=2)
    with pytest.raises(AmargosaArchiveError, match="row count"):
        audit_and_select(path, altered)
    altered = dict(record, source_id="other")
    with pytest.raises(AmargosaArchiveError, match="source record"):
        audit_and_select(path, altered)


def test_write_once_selection_stays_under_external_root(tmp_path):
    path, record = _pinned_archive(tmp_path, [_row()])
    summary, selected = audit_and_select(
        path, record, bounds=(549_000, 550_000, 4_085_000, 4_086_000)
    )
    output = _write_selection(tmp_path / "results" / "case-001", summary, selected, tmp_path)
    loaded = json.loads((output / "audit.json").read_text(encoding="utf-8"))
    assert loaded["selected_csv_sha256"]
    assert loaded["selected_record_count"] == 1
    assert "source_record_index" in (output / "selected.csv").read_text(encoding="utf-8").splitlines()[0]
    with pytest.raises(AmargosaArchiveError, match="already exists"):
        _write_selection(output, summary, selected, tmp_path)
    with pytest.raises(AmargosaArchiveError, match="external data root"):
        _write_selection(tmp_path.parent / "outside", summary, selected, tmp_path)


def test_m03_pipeline_bridge_keeps_source_row_ids_and_field_limits():
    rows = []
    source_index = 1
    for line, northing in enumerate((0.0, 50.0, 100.0, 150.0)):
        for easting in (0.0, 50.0, 100.0, 150.0, 200.0):
            rows.append({
                "source_record_index": source_index,
                "line_id": f"F{line:03d}",
                "easting_nad27_utm11_m": easting,
                "northing_nad27_utm11_m": northing,
                "levelled_tmi_nT": 50_000.0 + 0.3 * easting - 0.15 * northing,
                "radar_clearance_reported_m": 150.0 + 0.02 * northing,
            })
            source_index += 1
    for northing in (0.0, 50.0, 100.0, 150.0, 200.0):
        rows.append({
            "source_record_index": source_index,
            "line_id": "T000",
            "easting_nad27_utm11_m": 100.0,
            "northing_nad27_utm11_m": northing,
            "levelled_tmi_nT": 50_000.0 + 0.3 * 100.0 - 0.15 * northing,
            "radar_clearance_reported_m": 151.0,
        })
        source_index += 1
    record = {
        "source_id": "usgs-amargosa-full-1999-local",
        "rights_decision": "provider-link-only",
        "citation": "USGS contractor archive; local-only fixture test",
        "expected_bytes": 123,
    }
    result = process_m03(
        rows, record, "a" * 64, bounds=(-1.0, 201.0, -1.0, 201.0),
        flight_cluster_m=10.0, tie_cluster_m=10.0, grid_spacing_m=50.0,
        holdout_fraction=0.2, seed="amargosa-bridge-test-v1",
    )
    ids = [sample["source_record_index"] for sample in result["survey_samples"]]
    assert len(ids) == 25 and len(set(ids)) == 25
    assert ids == result["source_selection"]["selected_source_record_indices"]
    assert result["source_acquisition_receipt"]["local_only"] is True
    assert result["claims"]["inverse_model"] is False
    assert result["claims"]["scientific_release_accepted"] is False
    assert result["split"]["tie_lines_used_for_fit"] is False
    assert result["heldout_interpolation"]["heldout_row_count"] > 0
