import copy
import math
import os
from pathlib import Path
import statistics

import pytest

import sierra_vista_m02_repeat_scatter as repeat


def fixture():
    rows, points = [], []
    for i in range(50):
        lon, lat = -110.8 + (i % 10) * 0.06, 31.2 + (i // 10) * 0.06
        rows.append({k: str(v).encode() for k, v in dict(
            Station=f"s{i}", Long=lon, Lat=lat, g_2014=979000000,
            g_2015=979000000 + i % 7, sd_2014=3, sd_2015=4).items()})
        points.append((lon, lat))
    return rows, points


def test_geometry_only_plan_and_outer_isolation():
    rows, points = fixture()
    plan = repeat.plan_geometry(rows, points)
    result = repeat.estimate(rows, points, plan)
    assert result["pair_count"] >= 8
    assert result["modelling_eligible"] is False
    assert result["independent_background"] is False
    changed = copy.deepcopy(rows)
    for i in plan["outer_rows"]:
        for k in ("g_2014", "g_2015", "sd_2014", "sd_2015"):
            changed[i][k] = b"sealed"
    assert repeat.estimate(changed, points, plan) == result
    altered = copy.deepcopy(plan)
    altered["pairs"][0][0] = plan["outer_rows"][0]
    with pytest.raises(ValueError, match="geometry-only"):
        repeat.estimate(rows, points, altered)


def test_conditional_scale_and_missing_sd():
    rows, points = fixture()
    plan = repeat.plan_geometry(rows, points)
    result = repeat.estimate(rows, points, plan)
    expected = statistics.median(abs(c["contrast_microgal"]) for c in result["contrasts"])
    assert result["conditional_equivalent_epoch_scatter_microgal"] == pytest.approx(
        expected / (2 * repeat.NORMAL_ABS_MEDIAN))
    assert all(c["marginal_independence_scale_microgal"] == pytest.approx(math.sqrt(50))
               for c in result["contrasts"])
    rows[plan["development_rows"][0]]["sd_2014"] = b"0"
    with pytest.raises(ValueError, match="Nonpositive"):
        repeat.estimate(rows, points, plan)


def test_geometry_disagreement_and_known_positions_excluded():
    rows, points = fixture()
    rows[0]["Station"] = b"bv301"
    points[1] = (points[1][0] + 0.01, points[1][1])
    plan = repeat.plan_geometry(rows, points)
    assert plan["excluded"]["0"] == "non_survey_grade_or_prior_position"
    assert plan["excluded"]["1"] == "geometry_disagreement"


@pytest.mark.skipif(not os.environ.get("GEOPHYSICS_SIERRA_VISTA_SOURCE_DIR"),
                    reason="external pinned USGS source not supplied")
def test_actual_pinned_source():
    rows, points = repeat.load(Path(os.environ["GEOPHYSICS_SIERRA_VISTA_SOURCE_DIR"]))
    plan = repeat.plan_geometry(rows, points)
    result = repeat.estimate(rows, points, plan)
    assert plan["plan_sha256"] == "1a4be3c93fa4d016a4b208d0d965af787afa8d79ebcec0f7af54058e75c5cf2d"
    assert (result["development_rows"], len(plan["outer_rows"]), result["pair_count"]) == (41, 7, 19)
    assert result["conditional_equivalent_epoch_scatter_microgal"] == pytest.approx(2.3721635849569545)
    assert result["outer_values_decoded"] is False
