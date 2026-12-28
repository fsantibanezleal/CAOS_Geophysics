import copy
import os
from pathlib import Path

import pytest

import san_bernardino_m02_intake as intake


def line(station, minute):
    return (f"{station:>8}{34:3}{minute:4}{117:4}{1200:4}{10000:6}"
            f"{7952009:7}{-3376:10}{-7018:7}{1:5}{110:4}D{-6951:7}{-576:6}    ")


def test_geometry_partition_and_value_isolation():
    rows = [line(f"S{i}", i * 60) for i in range(50)]
    rows[20] = line("S19", 1200)
    plan = intake.make_plan(rows)
    assert plan["development_rows"] and plan["outer_rows"]
    assert plan["excluded"]["19"] == plan["excluded"]["20"] == "duplicate_station_id"
    baseline = intake.report(rows, plan)
    assert all(r["cba_sigma_mgal"] is None for r in baseline["development_rows"])
    changed = rows.copy()
    for i in plan["outer_rows"]:
        changed[i] = changed[i][:23] + "X" * 53 + changed[i][76:]
    assert intake.report(changed, plan) == baseline
    altered = copy.deepcopy(plan)
    altered["development_rows"].append(plan["outer_rows"][0])
    with pytest.raises(ValueError, match="geometry-only"):
        intake.report(rows, altered)


def test_invalid_values_and_source_identity_fail_closed():
    with pytest.raises(ValueError, match="coordinate"):
        intake.geometry(line("S1", 6000))
    with pytest.raises(ValueError, match="integer"):
        intake.integer("  NaN")
    with pytest.raises(ValueError, match="Changed USGS source"):
        intake.check(b"not the USGS source", "gravity.txt")
    rows = [line(f"S{i}", i * 60) for i in range(50)]
    plan = intake.make_plan(rows)
    i = plan["development_rows"][0]
    rows[i] = rows[i][:63] + "       " + rows[i][70:]
    with pytest.raises(ValueError, match="integer"):
        intake.report(rows, plan)


@pytest.mark.skipif(not os.environ.get("GEOPHYSICS_SAN_BERNARDINO_SOURCE_DIR"),
                    reason="external pinned USGS files not supplied")
def test_actual_pinned_usgs_source():
    rows = intake.read_sources(Path(os.environ["GEOPHYSICS_SAN_BERNARDINO_SOURCE_DIR"]))
    plan = intake.make_plan(rows)
    assert (len(rows), len(plan["development_rows"]), len(plan["outer_rows"])) == (615, 495, 112)
    assert plan["plan_sha256"] == "488ca8c897605339a2386f18738089f4071153c9e95dec757e6d1c8af1c30a50"
    result = intake.report(rows, plan)
    assert result["eligibility"]["modelling_eligible"] is False
    assert len(result["development_rows"]) == 495
    assert all(r["cba_sigma_mgal"] is None for r in result["development_rows"])
