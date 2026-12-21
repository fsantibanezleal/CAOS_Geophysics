"""Fail-closed M01 gravity-processing requirement controls."""

import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "data-pipeline"), str(ROOT / "tests" / "numerics")]
from gravity_processing import GravityContractError, process_survey  # noqa: E402
from test_gravity_processing import config, survey, terrain  # noqa: E402


def test_adversarial_GPC_001_tampered_lineage_refuses_replay():
    first = process_survey(survey(), config("gravity_disturbance"))["dataset"]
    first["history"][0]["output_values_sha256"] = "0" * 64
    with pytest.raises(GravityContractError):
        process_survey(first, config("bouguer_disturbance"))


def test_adversarial_GPC_002_invalid_latitude_cannot_enter_normal_gravity():
    data = survey()
    data["stations"][0]["latitude_deg"] = 90.000001
    with pytest.raises(GravityContractError, match="latitude_deg"):
        process_survey(data, config("gravity_disturbance"))


def test_adversarial_GPC_003_nonphysical_plate_density_refuses():
    with pytest.raises(GravityContractError, match="density_kg_m3"):
        process_survey(survey(), config("bouguer_disturbance", density_kg_m3=-2670.0))


def test_adversarial_GPC_004_duplicate_normal_correction_refuses():
    once = process_survey(survey(), config("gravity_disturbance"))["dataset"]
    with pytest.raises(GravityContractError, match="double correction"):
        process_survey(once, config("gravity_disturbance"))


def test_adversarial_GPC_005_unknown_station_metadata_refuses():
    data = survey()
    data["metadata"]["height_datum"] = "mean_sea_level"
    with pytest.raises(GravityContractError, match="height_datum"):
        process_survey(data, config())


def test_adversarial_GPC_006_orthometric_input_without_geoid_refuses():
    data = survey()
    data["metadata"].update(height_datum="orthometric", geoid_model="unprovided model")
    with pytest.raises(GravityContractError, match="geoid_m"):
        process_survey(data, config())


def test_adversarial_GPC_007_total_terrain_effect_cannot_masquerade_as_residual():
    data = survey()
    bad = terrain(data["stations"], kind="total_topographic_effect")
    with pytest.raises(GravityContractError, match="terrain.kind/unit"):
        process_survey(data, config("terrain_adjusted_disturbance", terrain=bad))


def test_adversarial_GPC_008_qc_outlier_is_flagged_not_dropped():
    data = survey(7)
    data["stations"][-1]["original_value"] += 100.0
    data["stations"][-1]["value_mgal"] += 100.0
    result = process_survey(data, config("gravity_disturbance"))
    assert result["qc"]["outlier_flag"] == [False] * 6 + [True]
    assert len(result["dataset"]["stations"]) == len(data["stations"]) == 7
    assert result["qc"]["excluded_station_ids"] == []


def test_adversarial_GPC_009_existing_export_directory_is_never_overwritten(tmp_path):
    source = tmp_path / "source.json"
    source.write_text(json.dumps({"dataset": survey(), "config": config()}), encoding="utf-8")
    destination = tmp_path / "existing"
    destination.mkdir()
    marker = destination / "keep.txt"
    marker.write_text("owner data", encoding="utf-8")
    env = os.environ.copy()
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
    run = subprocess.run(
        [sys.executable, str(ROOT / "data-pipeline" / "gravity_processing.py"),
         "--input", str(source), "--output-dir", str(destination)],
        capture_output=True, text=True, timeout=60, env=env,
    )
    assert run.returncode != 0
    assert marker.read_text(encoding="utf-8") == "owner data"
    assert sorted(p.name for p in destination.iterdir()) == ["keep.txt"]


def test_adversarial_GPC_010_wiki_diagram_keeps_readable_scientific_contract():
    folder = ROOT / "docs" / "methods" / "gravity-processing"
    text = (folder / "01_station-corrections.md").read_text(encoding="utf-8")
    assert all(term in text for term in ("gamma", "uncertainty", "other data", "Full M01"))
    svg_path = folder / "station-corrections.svg"
    svg = ET.parse(svg_path).getroot()
    assert svg.attrib["viewBox"] == "0 0 960 620"
    assert len(svg.findall(".//{http://www.w3.org/2000/svg}text")) >= 15
