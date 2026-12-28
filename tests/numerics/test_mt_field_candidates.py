"""Offline contracts for the bounded M06 alternative-source screen."""
import copy
import json
import os
from pathlib import Path

import numpy as np
import pytest

import screen_mt_field_candidates as candidates
from screen_mt_field_candidates import numeric_sections, validate_manifest, verify_bytes, screen
from mt_field_qc import MTFieldQCError, _raw_tensor, tensor_gate

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "docs/validation/m06-eyre-2014-manifest.json"
REPORT = ROOT / "docs/validation/m06-eyre-2014-screen.json"


def test_manifest_and_negative_receipt():
    manifest = json.loads(MANIFEST.read_bytes())
    report = json.loads(REPORT.read_bytes())
    provenance = json.loads((REPORT.parent / "m06-eyre-2014-provenance.json").read_bytes())
    validate_manifest(manifest)
    assert len(manifest["stations"]) == len(report["results"]) == 30
    assert len(provenance["stations"]) == 30
    assert not report["inversion_performed"] and not report["runtime_eligible"]
    for source, result, station in zip(manifest["stations"], report["results"], provenance["stations"], strict=True):
        assert source["station_id"] == result["station_id"]
        assert source["edi"]["sha256"] == result["source_sha256"]
        assert station["station_id"] == source["station_id"]
        assert station["input_sha256"] == source["edi"]["sha256"]
        assert station["license"] == "CC-BY-4.0"
        assert result["status"] == "tensor_ineligible"
        assert result["parser_agreement"] == "all_frequency_impedance_variance_mt_metadata_1.0.10"
        assert max(result["tensor_wrms"].values()) > 3
        assert not result["inversion_performed"]


def test_reject_identity_rights_and_path_changes():
    original = json.loads(MANIFEST.read_bytes())
    for field, value in (("url", "edi/../../other.edi"), ("license", "unknown"),
                         ("sha256", "x" * 64), ("size", 1000001), ("station", "../bad")):
        modified = copy.deepcopy(original)
        modified["stations"][0]["edi"][field] = value
        with pytest.raises(ValueError):
            validate_manifest(modified)
    modified = copy.deepcopy(original)
    modified["stations"].append(modified["stations"][0])
    with pytest.raises(ValueError):
        validate_manifest(modified)
    with pytest.raises(ValueError):
        verify_bytes(b"wrong", original["stations"][0]["edi"])


def test_untyped_headers_never_create_frame_evidence():
    raw = (ROOT / "data/fixtures/edi/halfspace-100-native.edi").read_bytes()
    original, n = numeric_sections(raw)
    assert n == 0
    modified = raw.replace(b">=MTSECT", b">NONE ID=None CHTYPE=None X=0 Y=0 AZM=0 ACQCHAN=1\n>=MTSECT")
    blocks, n = numeric_sections(modified)
    assert n == 1
    _, z, variance, _, _ = _raw_tensor(blocks)
    _, expected_z, expected_variance, _, _ = _raw_tensor(original)
    assert (z == expected_z).all() and (variance == expected_variance).all()
    assert tensor_gate(z, variance)["passes"]
    with pytest.raises(MTFieldQCError):
        numeric_sections(modified.replace(b"CHTYPE=None", b"CHTYPE=HX"))


def test_missing_sources_never_become_eligible(tmp_path):
    manifest = json.loads(MANIFEST.read_bytes())
    result = screen(manifest, tmp_path)
    assert all(row["status"] == "screen_rejected" for row in result["results"])
    assert not result["runtime_eligible"] and not result["inversion_performed"]


def test_station_record_must_bind_source_and_license(monkeypatch):
    manifest = json.loads(MANIFEST.read_bytes())
    manifest["stations"] = manifest["stations"][:1]
    row = manifest["stations"][0]
    record = {"ausmt_id": row["station_id"], "distribution": {
        "license": "CC-BY-4.0", "edi_available": True, "edi_path": row["edi"]["url"]},
        "provenance": {"input_sha256": row["edi"]["sha256"], "input_file": "original.edi"}}
    monkeypatch.setattr(candidates, "fetch", lambda *args: json.dumps(record).encode())
    assert candidates.station_provenance(manifest)["stations"][0]["input_sha256"] == row["edi"]["sha256"]
    record["provenance"]["input_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="provenance mismatch"):
        candidates.station_provenance(manifest)


def test_independent_field_wrms():
    directory = os.environ.get("M06_EYRE_DATA_DIR")
    if not directory:
        pytest.skip("Set M06_EYRE_DATA_DIR to the pinned external EDI directory")
    from mt_metadata.transfer_functions.io.edi import EDI

    manifest = json.loads(MANIFEST.read_bytes())
    report = json.loads(REPORT.read_bytes())
    for source, result in zip(manifest["stations"], report["results"], strict=True):
        path = Path(directory) / (source["edi"]["station"] + ".edi")
        candidates.verify_bytes(path.read_bytes(), source["edi"])
        parsed = EDI(fn=path)
        z, sigma = np.asarray(parsed.z), np.asarray(parsed.z_err)

        def wrms(value, sd):
            return np.sqrt(np.mean(np.concatenate((value.real / sd, value.imag / sd)) ** 2))

        scores = {"xx": wrms(z[:, 0, 0], sigma[:, 0, 0]),
                  "yy": wrms(z[:, 1, 1], sigma[:, 1, 1]),
                  "antisymmetry": wrms(z[:, 0, 1] + z[:, 1, 0], sigma[:, 0, 1] + sigma[:, 1, 0])}
        for key, value in scores.items():
            assert value == pytest.approx(result["tensor_wrms"][key], rel=1e-12, abs=1e-12)
