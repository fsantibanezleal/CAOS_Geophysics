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


def test_orthometric_terrain_replay():
    oracle = json.loads((ROOT / "frontend/src/api/gravity-height-terrain-oracle.json").read_text())
    case = next(c for c in oracle["cases"] if c["target"] == "terrain_adjusted_disturbance")
    from import_gravity_browser import COLUMNS
    import csv
    import io
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow((*COLUMNS, "geoid_m", "geoid_sigma_m", "terrain_residual_mgal", "terrain_sigma_mgal"))
    for i, r in enumerate(oracle["stations"]):
        writer.writerow([r["station_id"], r["latitude_deg"], r["longitude_deg"], r["receiver_height_m"], r["surface_height_m"],
                         r["original_value"], r["gravity_sigma"], r["receiver_sigma_m"], r["surface_sigma_m"],
                         r["latitude_sigma_deg"], r["geoid_m"], r["geoid_sigma_m"],
                         oracle["terrain"]["additions_mgal"][i], oracle["terrain"]["sigma_mgal"][i]])
    source, bundle = stream.getvalue().encode(), fixture()[1]
    bundle["hash"] = sha256(source).hexdigest()
    bundle["options"].update(target=case["target"], uncertainty="conservative", heightDatum="orthometric",
                             geoidModel="Authored synthetic geoid control", terrain=dict(density=2670,
                             sourceSha256=oracle["terrain"]["source_sha256"], method=oracle["terrain"]["method"]))
    bundle["rows"] = [dict(id=r["station_id"], value=case["values"][i], sigma=case["sigma"][i])
                      for i, r in enumerate(oracle["stations"])]
    result = replay(source, bundle)
    assert result["dataset"]["metadata"]["height_datum"] == "orthometric"
    assert result["dataset"]["state"] == "terrain_adjusted_disturbance"
    bundle["options"]["terrain"]["density"] = 2500
    with pytest.raises(ValueError, match="density"):
        replay(source, bundle)
