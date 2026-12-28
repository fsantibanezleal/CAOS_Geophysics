"""Focused negative controls for the field custody audit."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
from usgs_absolute_gravity import analyze  # noqa: E402
from usgs_field_custody import audit_repeats, verify  # noqa: E402


def control():
    rows = [{"ObjectId": i, "Station": "A", "Latitude__NAD83_": 35,
             "Longitude__NAD83_": -112, "Elevation__m_NAVD88_": 1000,
             "Transfer_height__cm_": 100, "Setup_height__cm_": 3,
             "Gradient__microGal_cm_": -3, "Gravity__microGal_": 980000000 + 12 * i,
             "Uncertainty__microGal_": 10, "Set_Scatter__microGal_": 2,
             "Number_of_sets": 6, "Date": f"2020-01-0{i}", "Time__UTC_": "12:00:00"}
            for i in (1, 2, 3)]
    result = analyze(rows)
    view = {"schema": "usgs-sgp-view-1", "source": "control", "service": "control",
            "rights": "CC0-1.0", "retrieved_utc": "control", "analysis_sha256": "control",
            "response_hashes": [], "records": result["records"], "repeat": result["repeat"],
            "limits": result["limits"]}
    return rows, view


def test_source_unit_differences_and_group_identity():
    rows, view = control()
    result = audit_repeats(rows, view)
    assert result["measurements"] == 3 and result["repeated_groups"] == 1
    assert result["max_repeat_arithmetic_error_mgal"] < 3e-10
    for mutate in (lambda v: v.update(field_truth=[1]),
                   lambda v: v["repeat"][0]["measurement_ids"].reverse(),
                   lambda v: v["repeat"][0]["delta_from_first_mgal"].__setitem__(1, 1),
                   lambda v: v["repeat"].clear()):
        changed = deepcopy(view)
        mutate(changed)
        with pytest.raises(ValueError):
            audit_repeats(rows, changed)


def test_unpinned_source_fails_before_replay(tmp_path):
    (tmp_path / "manifest.json").write_text("{}", encoding="utf-8")
    view = tmp_path / "view.json"
    view.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="frozen field"):
        verify(tmp_path, view)
