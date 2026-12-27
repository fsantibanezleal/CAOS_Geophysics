import hashlib
import json
import os
from pathlib import Path

import pytest

from gravity_ivrea import audit, NAME, SHA, slab_summary

ROOT = Path(__file__).resolve().parents[2]


def test_ivrea_projection_and_limits():
    raw = (ROOT / "data/derived/field/ivrea/browser.json").read_bytes()
    manifest = json.loads((ROOT / "data/m02-ivrea-source.json").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == manifest["projection_sha256"]
    data = json.loads(raw)
    assert len(data["rows"]) == 206
    assert len({r[1] for r in data["rows"]}) == 206
    assert data["rows"][7][0] == 8  # The provider's index has a gap.
    assert data["source_sha256"] == SHA == manifest["sha256"]
    assert data["field_inversion_eligible"] is False
    summary = slab_summary(data["rows"])
    assert summary["mean_mgal"] == pytest.approx(-13.944961652762945)
    assert summary["rms_mgal"] == pytest.approx(16.996278797050824)
    assert slab_summary(data["rows"], 3000)["mean_mgal"] < summary["mean_mgal"]


def test_ivrea_original_reproduces_projection():
    root = os.environ.get("GEOPHYSICS_IVREA_SOURCE")
    if not root:
        pytest.skip("Set GEOPHYSICS_IVREA_SOURCE to the original source directory")
    data = audit(Path(root) / NAME)
    raw = (json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()
    assert raw == (ROOT / "data/derived/field/ivrea/browser.json").read_bytes()
