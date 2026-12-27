"""Verify the published Madoi projection and optional original workbooks."""
import hashlib
import json
import os
from pathlib import Path

import pytest

from magnetic_madoi import audit, PINS

ROOT = Path(__file__).resolve().parents[2]


def test_madoi_projection_identity_and_scientific_limits():
    source = json.loads((ROOT / "data/m04-madoi-source.json").read_bytes())
    raw = (ROOT / "data/derived/field/madoi/browser.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == source["browser_sha256"]
    data = json.loads(raw)
    assert len(data["grid"]) == 7192 and data["masked_cells"] == 6920
    assert len(data["rocks"]) == 36
    assert len({r[0] for r in data["grid"]}) == len(data["grid"])
    assert any(r["longitude"] is None for r in data["rocks"])
    assert data["field_inversion_eligible"] is False
    assert {f["name"]: (f["bytes"], f["sha256"]) for f in source["files"]} == PINS


def test_original_madoi_workbooks_reproduce_projection():
    directory = os.environ.get("GEOPHYSICS_MADOI_SOURCE")
    if not directory:
        pytest.skip("Set GEOPHYSICS_MADOI_SOURCE to the pinned original workbooks")
    result = audit(Path(directory))
    raw = (json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
    assert raw == (ROOT / "data/derived/field/madoi/browser.json").read_bytes()
