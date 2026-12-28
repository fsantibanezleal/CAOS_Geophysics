import copy

import pytest

import kilauea_gravity_candidate as qc


def fixture_rows():
    rows = []
    for i in range(180):
        r = dict.fromkeys(qc.HEADER, "1")
        r.update(Station=str(i + 1), Easting=str(200000 + 600 * i),
                 Northing=str(2100000 + 600 * (i % 3)),
                 MeterGrav="10", StdDev="0.03", MDDriftCorr="1",
                 DDriftCorr="2", LatCorr="3", FACorr="4", TerrCorr="5",
                 CBAGrav="5", EllipsoidalHeight="100", EllipsoidalHeightErr="0.1",
                 OrthometricElevation="80", OrthometricElevationErr="0.1")
        rows.append(r)
    return rows


def test_split_is_geometry_only_and_outer_is_not_scored():
    rows = fixture_rows()
    plan = qc.split_geometry(rows)
    assert plan["preexposed_block_rows"] == [0]
    assert not set(plan["outer_rows"]) & set(plan["development_rows"])
    assert all(not set(f["fit_rows"]) & set(f["validation_rows"]) for f in plan["folds"])
    for i in plan["outer_rows"] + plan["preexposed_block_rows"]:
        rows[i]["CBAGrav"] = "sealed"
        rows[i]["StdDev"] = "sealed"
    assert qc.split_geometry(rows) == plan
    result = qc.development_qc(rows, plan)
    assert result["max_cba_formula_discrepancy_mgal"] == 0
    assert result["modelling_eligible"] is False
    assert result["outer_values_read_for_qc"] is False
    tampered = copy.deepcopy(plan)
    tampered["development_rows"].append(plan["outer_rows"][0])
    with pytest.raises(ValueError, match="replay"):
        qc.development_qc(rows, tampered)


def test_reject_geometry_and_report_formula_disagreement():
    rows = fixture_rows()
    with pytest.raises(ValueError, match="Duplicate"):
        qc.split_geometry(rows + [rows[0]])
    plan = qc.split_geometry(rows)
    rows[plan["development_rows"][0]]["CBAGrav"] = "6"
    result = qc.development_qc(rows, plan)
    assert result["formula_discrepancies_above_tolerance"] == 1
    assert result["max_cba_formula_discrepancy_mgal"] == 1
    rows[plan["development_rows"][0]]["StdDev"] = "0"
    with pytest.raises(ValueError, match="Nonpositive"):
        qc.development_qc(rows, plan)


def test_reject_unpinned_source(tmp_path):
    p = tmp_path / "candidate.csv"
    p.write_text("not a source", encoding="utf-8")
    with pytest.raises(ValueError, match="pinned"):
        qc.read_source(p)
