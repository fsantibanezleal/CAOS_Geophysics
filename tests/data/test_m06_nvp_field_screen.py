import copy
import json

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
