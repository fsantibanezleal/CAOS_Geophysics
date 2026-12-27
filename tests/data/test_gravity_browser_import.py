"""Native continuation verifies browser source identity and rejects altered results."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from import_gravity_browser import replay


def fixture():
    source = (b"station_id,latitude_deg,longitude_deg,receiver_height_m,surface_height_m,"
              b"gravity_mgal,gravity_sigma_mgal,receiver_sigma_m,surface_sigma_m,latitude_sigma_deg\n"
              b"A,45,0,1234,1200,980001,0.1,0.2,0.3,0.001")
    oracle = json.loads((ROOT / "frontend/src/api/gravity-correction-oracle.json").read_text())
    case = next(c for c in oracle["cases"] if c["target"] == "bouguer_disturbance" and c["model"] == "independent_first_order")
    bundle = dict(schema="gravity-browser-corrections-1", hash=sha256(source).hexdigest(),
                  citation="Authored control", kind="synthetic_control",
                  instrument=dict(calibration="applied", drift="not_applicable", tide="not_applicable"),
                  instrumentCitation="Synthetic control",
                  options=dict(target="bouguer_disturbance", uncertainty="independent", density=2670, densitySigma=20),
                  rows=[dict(id="A", value=case["values"][1], sigma=case["sigma"][1])])
    return source, bundle


def test_native_replay():
    source, bundle = fixture()
    result = replay(source, bundle)
    assert result["dataset"]["metadata"]["source_kind"] == "synthetic_control"
    assert result["dataset"]["state"] == "bouguer_disturbance"
    assert len(result["dataset"]["history"]) == 3


def test_reject_altered_source_and_result():
    source, bundle = fixture()
    with pytest.raises(ValueError, match="SHA-256"):
        replay(source + b" ", bundle)
    bundle["rows"][0]["value"] += 1
    with pytest.raises(ValueError, match="mismatch"):
        replay(source, bundle)
    bundle["instrument"]["calibration"] = "not_applicable"
    with pytest.raises(ValueError, match="Instrument"):
        replay(source, bundle)
