import copy
from collections import Counter
import json
import os
from pathlib import Path

import pytest

import m06_nvp_field_screen as nvp


def test_pinned_cohort_and_rights():
    manifest = json.loads(nvp.MANIFEST.read_bytes())
    nvp.validate(manifest)
    assert len(manifest["stations"]) == 49
    changed = copy.deepcopy(manifest)
    changed["stations"][0]["license"] = "unknown"
    with pytest.raises(ValueError, match="station contract"):
        nvp.validate(changed)
    changed = copy.deepcopy(manifest)
    changed["stations"].pop()
    with pytest.raises(ValueError, match="cohort"):
        nvp.validate(changed)


def control(monkeypatch):
    raw = (b">HEAD\nDATAID=A1\nEMPTY=1e32\n>MTSECT\nNFREQ=6\n"
           b">FREQ // 6\n10 1 5 2 4 3\n>ZXXR // 6\nnot numeric\n>END\n")
    manifest = json.loads(nvp.MANIFEST.read_bytes())
    manifest["stations"] = manifest["stations"][:1]
    station = manifest["stations"][0]
    station.update(bytes=len(raw), sha256=nvp.sha(raw))
    monkeypatch.setattr(nvp, "COUNT", 1)
    return manifest, [(station, "unused.edi", raw)]


def test_frequency_plan_does_not_score_and_rejects_tampering(monkeypatch):
    manifest, entries = control(monkeypatch)
    monkeypatch.setattr(nvp.qc, "tensor_gate", lambda *_: pytest.fail("No scoring during planning"))
    plan = nvp.frequency_plan(manifest, entries)
    assert plan["stations"][0]["heldout_indices"] == [2]
    changed = copy.deepcopy(plan)
    changed["stations"][0]["training_indices"].append(2)
    with pytest.raises(ValueError, match="source-bound replay"):
        nvp.screen(manifest, entries, changed)


def test_source_order_and_bytes_fail_closed(monkeypatch):
    manifest, entries = control(monkeypatch)
    station, path, raw = entries[0]
    with pytest.raises(ValueError, match="byte identity"):
        nvp.frequency_plan(manifest, [(station, path, raw + b" ")])
    with pytest.raises(ValueError, match="Incomplete"):
        nvp.frequency_plan(manifest, [])


@pytest.mark.skipif(not os.environ.get("GEOPHYSICS_M06_NVP_RECEIPT_DIR"),
                    reason="external authentic QC receipts not supplied")
def test_frozen_authentic_receipt_has_no_inverse_or_heldout_departures():
    folder = Path(os.environ["GEOPHYSICS_M06_NVP_RECEIPT_DIR"])
    plan_raw = (folder / "frequency-plan-v1.json").read_bytes()
    report_raw = (folder / "screen-v1.json").read_bytes()
    pin = json.loads(nvp.PLAN_PIN.read_bytes())
    assert nvp.sha(plan_raw) == pin["plan_file_sha256"]
    assert nvp.sha(report_raw) == "02b931dae14c5a36d450eb2d96a5525cfd255fbf4491c419ea5eed23b609d8c3"
    plan, report = json.loads(plan_raw), json.loads(report_raw)
    assert plan["plan_sha256"] == report["plan_sha256"] == pin["plan_sha256"]
    assert Counter(s["status"] for s in report["results"]) == {
        "tensor_ineligible": 42, "blocked": 6, "frame_blocked": 1}
    for partition, result in zip(plan["stations"], report["results"]):
        assert partition["station"] == result["station"]
        assert result["inversion_performed"] is False and result["heldout_metrics"] is None
        if "tensor_1d" in result:
            gate = result["tensor_1d"]
            assert gate["per_period_source_indices"] == partition["training_indices"]
            assert not set(gate["per_period_source_indices"]) & set(partition["heldout_indices"])
            assert all(len(v) == len(partition["training_indices"])
                       for v in gate["per_period_normalized"].values())
