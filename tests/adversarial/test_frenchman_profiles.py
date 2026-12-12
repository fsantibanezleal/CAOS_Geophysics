"""Failure-oriented Frenchman source and derivative checks."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from magnetic_frenchman_flat import FrenchmanError, parse_archive
from magnetic_frenchman_profiles import EXPECTED_FIELDS, ProfileBundleError, build_bundle
from magnetic_taos_qc import TaosError, parse_archive as parse_taos_archive


def test_adversarial_changed_provider_bytes_are_refused_before_normalization(tmp_path: Path) -> None:
    raw = tmp_path / "source.xyz"
    raw.write_bytes(b"mutated provider bytes\n")
    record = {"expected_bytes": raw.stat().st_size, "sha256": "0" * 64}
    with pytest.raises(FrenchmanError, match="SHA-256"):
        parse_archive(raw, tmp_path / "observations.csv", record=record)
    assert not (tmp_path / "observations.csv").exists()


def test_adversarial_changed_taos_archive_hash_is_refused(tmp_path: Path) -> None:
    raw = tmp_path / "tlines.asc"
    raw.write_bytes(b"changed Taos archive bytes\n")
    record = {"expected_bytes": raw.stat().st_size, "sha256": "0" * 64}
    with pytest.raises(TaosError, match="SHA-256"):
        parse_taos_archive(raw, tmp_path / "taos.csv", record=record)
    assert not (tmp_path / "taos.csv").exists()


def test_adversarial_frenchman_data_are_not_admitted_as_induced_only_m04_truth() -> None:
    manifest_path = ROOT / "data/derived/field/frenchman-flat/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    joined = " ".join(manifest["limitations"]).lower()
    assert "do not qualify an induced-only susceptibility inversion" in joined
    assert "not corrected, leveled, gridded" in joined


def test_adversarial_taos_source_remains_qc_only() -> None:
    ledger = json.loads((ROOT / "data/source-ledger.json").read_text(encoding="utf-8"))
    record = next(item for item in ledger["sources"] if item["source_id"] == "usgs-taos-airborne-lines")
    assert record["rights_decision"] == "provider-link-only"
    assert "not the magnetic-sensor trajectory" in record["use"]
    assert "No levelling, correction, provider-grid reproduction, inversion or field-data acceptance" in record["use"]


def test_adversarial_normalized_byte_drift_is_refused_against_qc_manifest(tmp_path: Path) -> None:
    source = tmp_path / "observations.csv"
    source.write_text("source_line_number,survey_line_id\n10,A\n", encoding="utf-8")
    qc = tmp_path / "qc.json"
    qc.write_text(json.dumps({
        "schema": "inverse-earth.usgs-frenchman-flat-local-qc/v1",
        "source_id": "usgs-frenchman-flat-ground-magnetic",
        "normalized_csv_sha256": "0" * 64, "normalized_csv_bytes": source.stat().st_size,
        "normalized_records": 1, "per_line_record_counts": {"A": 1},
    }), encoding="utf-8")
    with pytest.raises(ProfileBundleError, match="QC manifest"):
        build_bundle(source, qc, tmp_path / "bundle")
    assert not (tmp_path / "bundle").exists()


def test_adversarial_closure_exposes_mutated_channel_and_excludes_zero_total_sentinel(tmp_path: Path) -> None:
    source = tmp_path / "observations.csv"
    rows = []
    for source_line, mag, diurnal in ((10, "50000.25", "0"), (11, "0", "2")):
        row = {field: "" for field in EXPECTED_FIELDS}
        row.update({
            "source_line_number": str(source_line), "survey_line_id": "A", "source_date_section": "2010/09/24",
            "x_NCS27CZ_USft": "1", "y_NCS27CZ_USft": "2", "NGVD29_USft": "100",
            "SensorElev29_ft": "110", "Diurnal_nT": diurnal, "Mag_nT": mag, "BaseMag_nT": "50000",
            "Dist": "1", "Dist1": "1", "Operator": "adversarial", "SensorHt_m": "3.048",
            "TopConsoleHt_m": "1", "AcqDir": "N", "Time_UTC": "00:00:01", "x_UTMmNAD27": str(source_line),
            "y_UTMmNAD27": "2000", "NAVD88_USft": "100", "DATE": "09/24/10", "Notes": "",
            "Diurnal_nT_qc": "present", "Mag_nT_qc": "present",
        })
        rows.append(row)
    with source.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=EXPECTED_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    source_digest = hashlib.sha256(source.read_bytes()).hexdigest()
    qc = tmp_path / "qc.json"
    qc.write_text(json.dumps({
        "schema": "inverse-earth.usgs-frenchman-flat-local-qc/v1",
        "source_id": "usgs-frenchman-flat-ground-magnetic", "normalized_csv_sha256": source_digest,
        "normalized_csv_bytes": source.stat().st_size, "normalized_records": 2,
        "per_line_record_counts": {"A": 2}, "source_sha256": "a" * 64,
        "source_bytes": 2, "source_url": "https://example.org/source", "citation": "Test source",
        "rights_decision": "provider-link-only", "coordinate_reference": "NAD27 / UTM zone 11N",
    }), encoding="utf-8")
    manifest = build_bundle(source, qc, tmp_path / "bundle")
    closure = manifest["channel_closure"]
    assert closure["valid_closure_count"] == 1
    assert closure["closure_mean_nT"] == pytest.approx(0.25)
    assert closure["closure_within_0_01_nT"] == 0
    profile = manifest["profiles"][0]
    assert profile["records"] == 2
