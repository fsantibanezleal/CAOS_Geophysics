import os
from pathlib import Path

import pyproj
import pytest

import kilauea_gravity_candidate as source
import kilauea_m02_field_intake as intake
from test_kilauea_gravity_candidate import fixture_rows


@pytest.fixture
def synthetic(tmp_path, monkeypatch):
    rows = fixture_rows()
    inverse = pyproj.Transformer.from_crs(32605, 4326, always_xy=True)
    for row in rows:
        lon, lat = inverse.transform(float(row["Easting"]), float(row["Northing"]))
        row.update(Longitude=str(lon), Latitude=str(lat))
    metadata = tmp_path/"metadata.xml"
    metadata.write_bytes(b"authored metadata control")
    monkeypatch.setattr(intake, "METADATA_BYTES", metadata.stat().st_size)
    monkeypatch.setattr(intake, "METADATA_SHA256", intake.sha(metadata.read_bytes()))
    monkeypatch.setattr(source, "read_source", lambda path: rows)
    plan = tmp_path/"plan.json"
    plan.write_bytes(source.canonical(source.split_geometry(rows)))
    return rows, metadata, plan


def test_development_only_projection_formula_and_unknown_sigma(synthetic):
    rows, metadata, plan = synthetic
    result = intake.report(Path("unused.csv"), metadata, plan)
    assert result["diagnostics"]["max_horizontal_discrepancy_m"] < 0.001
    assert result["diagnostics"]["formula_flag_count"] == 0
    assert result["eligibility"]["modelling_eligible"] is False
    assert all(r["gravity"]["cba_sigma_mgal"] is None for r in result["development_rows"])
    index = result["development_rows"][0]["source_row"]
    rows[index]["CBAGrav"] = "6"
    rows[index]["Easting"] = str(float(rows[index]["Easting"]) + 10)
    changed = intake.report(Path("unused.csv"), metadata, plan)
    assert changed["diagnostics"]["formula_flag_count"] == 1
    assert changed["diagnostics"]["max_formula_discrepancy_mgal"] == 1
    assert changed["diagnostics"]["max_horizontal_discrepancy_m"] == pytest.approx(10)


def test_outer_values_do_not_affect_evidence_and_plan_and_metadata_are_bound(synthetic):
    rows, metadata, plan = synthetic
    baseline = intake.report(Path("unused.csv"), metadata, plan)
    for index in source.split_geometry(rows)["outer_rows"]:
        rows[index].update(CBAGrav="sealed", StdDev="sealed", Latitude="sealed")
    assert intake.report(Path("unused.csv"), metadata, plan) == baseline
    saved = plan.read_bytes()
    plan.write_bytes(saved+b" ")
    with pytest.raises(ValueError, match="Plan receipt"):
        intake.report(Path("unused.csv"), metadata, plan)
    plan.write_bytes(saved)
    metadata.write_bytes(b"x"*metadata.stat().st_size)
    with pytest.raises(ValueError, match="SHA-256"):
        intake.report(Path("unused.csv"), metadata, plan)


def test_rejects_missing_or_nonpositive_error_without_substitution(synthetic):
    rows, metadata, plan = synthetic
    index = source.split_geometry(rows)["development_rows"][0]
    for value in ("", "nan", "0", "-1"):
        rows[index]["EllipsoidalHeightErr"] = value
        with pytest.raises(ValueError):
            intake.report(Path("unused.csv"), metadata, plan)


@pytest.mark.skipif(not os.environ.get("GEOPHYSICS_KILAUEA_SOURCE_DIR"), reason="external USGS source not supplied")
def test_actual_pinned_usgs_source():
    directory = Path(os.environ["GEOPHYSICS_KILAUEA_SOURCE_DIR"])
    result = intake.report(directory/"Kilauea_Bouguer_Gravity_Survey_2023_Data.csv",
                           directory/"usgs-metadata.xml", directory/"geometry-plan-v1.json")
    assert len(result["development_rows"]) == 250
    assert result["diagnostics"]["formula_flag_count"] == 47
    assert result["diagnostics"]["max_formula_discrepancy_mgal"] == pytest.approx(0.011976499)
    assert result["eligibility"]["modelling_eligible"] is False
