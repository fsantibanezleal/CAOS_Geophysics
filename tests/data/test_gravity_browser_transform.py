"""Browser handoff to the real native transform, with explicit synthetic geometry."""
import csv
from hashlib import sha256
import io
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
from gravity_browser_transform import run
from gravity_transform_controls import control_request


def handoff_control():
    request, _ = control_request(0)
    correction, g = request["correction_result"], request["geometry"]
    source = io.StringIO(newline="")
    writer = csv.writer(source)
    writer.writerow("station_id latitude_deg longitude_deg receiver_height_m surface_height_m gravity_mgal gravity_sigma_mgal receiver_sigma_m surface_sigma_m latitude_sigma_deg".split())
    for r in correction["dataset"]["stations"]:
        writer.writerow([r[k] for k in ("station_id", "latitude_deg", "longitude_deg", "receiver_height_m", "surface_height_m", "original_value", "gravity_sigma", "receiver_sigma_m", "surface_sigma_m", "latitude_sigma_deg")])
    geometry = io.StringIO(newline="")
    writer = csv.writer(geometry)
    writer.writerow("station_id easting_m northing_m mask mask_reason".split())
    for i, sid in enumerate(g["station_ids"]):
        writer.writerow([sid, g["easting_m"][i], g["northing_m"][i], str(g["mask"][i]).lower(), g["mask_reasons"][i] or ""])
    raw, geo = source.getvalue().encode(), geometry.getvalue()
    bundle = dict(schema="gravity-browser-corrections-1", hash=sha256(raw).hexdigest(), kind="synthetic_control",
                  citation="Authored prism control", instrument={"calibration":"applied", "drift":"not_applicable", "tide":"not_applicable"},
                  instrumentCitation="Synthetic SI control", options=dict(target="gravity_disturbance", uncertainty="independent", density=2670, densitySigma=0),
                  rows=[dict(id=r["station_id"], value=v, sigma=s) for r,v,s in zip(correction["dataset"]["stations"], correction["qc"]["derived_mgal"], correction["processing"]["uncertainty_mgal"], strict=True)])
    config = {**request["config"], "depths_m":[160], "dampings":[0.01]}
    handoff = dict(schema="gravity-browser-transform-1", correction=bundle, geometry=geo,
                   geometrySha256=sha256(geo.encode()).hexdigest(), config=config,
                   declarations={k:g[k] for k in ("metric_crs", "mapping_citation", "source_free_citation", "geometry_error_citation")})
    return raw, handoff


def test_verified_browser_to_native_transform(tmp_path):
    source, handoff = handoff_control()
    receipt = run(source, handoff, tmp_path / "result")
    assert (tmp_path / "result" / "result.json").is_file()
    assert receipt["full_method_accepted"] is False


def test_reject_changed_geometry_and_source(tmp_path):
    source, handoff = handoff_control()
    with pytest.raises(ValueError, match="SHA-256"):
        run(source + b" ", handoff, tmp_path / "result")
    handoff["geometry"] += " "
    with pytest.raises(ValueError, match="Geometry CSV SHA-256"):
        run(source, handoff, tmp_path / "result")
