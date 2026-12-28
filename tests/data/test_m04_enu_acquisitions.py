"""Bounded ENU truth and request tests without historical S2 data or inversion."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("m04_enu", ROOT / "scripts/generate_m04_enu_acquisitions.py")
enu = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(enu)
from magnetic_survey import plan_geometry
from magnetic_survey_json import InputError, parse_request


@pytest.mark.parametrize("remanence", [[0., 0., 0.], [1.4, -2.2, .7]])
def test_enu_truth_against_independent_dipole(remanence):
    bounds = [-390., -100., -590., -130., -620., -240.]
    body = dict(bounds_enu_m=bounds, chi_si=.016, remanence_enu_a_per_m=remanence)
    points = np.array([[23000., -18000., 21000.], [-26000., 21000., 17000.]])
    edges = np.array(bounds).reshape(3, 2)
    r = points-edges.mean(axis=1)
    distance = np.linalg.norm(r, axis=1)
    unit = r/distance[:, None]
    # Independent ENU field convention, with positive inclination downward.
    i, d = np.deg2rad(enu.FIELD[1:])
    direction = np.array([np.cos(i)*np.sin(d), np.cos(i)*np.cos(d), -np.sin(i)])
    m = .016*enu.FIELD[0]*1e-9/enu.MU0*direction + remanence
    moment = m*np.prod(edges[:, 1]-edges[:, 0])
    expected = enu.MU0/(4*np.pi)*(3*unit*(unit @ moment)[:, None]-moment)/distance[:, None]**3*1e9
    actual = enu.components_enu(points, [body])
    assert np.linalg.norm(actual-expected)/np.linalg.norm(expected) < .003
    assert np.all(np.sign(actual) == np.sign(expected))


@pytest.mark.parametrize("quantity", enu.QUANTITIES)
def test_closed_request_and_original_identity(quantity):
    doc, original, truth = enu.request("induced", quantity)
    plan = plan_geometry(parse_request(enu.canonical(doc)))
    assert doc["source"]["id"] == f"M04ENU1-induced-{quantity}"
    assert doc["source"]["original_sha256"] == enu.sha(original) == truth["original_sha256"]
    assert doc["source"]["original_bytes"] == len(original)
    assert plan["identity"]["seal_sha256"] == truth["geometry_seal_sha256"]
    assert len(plan["partition"]["outer_rows"]["data"]) > 0
    assert not truth["claims"]["field_accepted"]


def test_null_and_coverage_are_distinct_controls():
    doc, _, truth = enu.request("null", "exact_total_anomaly_nT")
    assert np.all(np.asarray(truth["clean_observable_nT"]) == 0.)
    assert np.any(np.asarray(doc["observations"]["values"]["data"]) != 0.)
    doc, _, truth = enu.request("coverage", "linear_tmi_nT")
    assert truth["geometry_seal_sha256"] is None
    with pytest.raises(InputError) as error:
        plan_geometry(parse_request(enu.canonical(doc)))
    assert error.value.code == "partition"


def test_wrong_field_declares_distinct_direction():
    doc, _, truth = enu.request("wrongfield", "linear_tmi_nT")
    assert truth["physical_field_F_I_D"] != truth["declared_field_F_I_D"]
    assert doc["inducing_field"]["I_deg"] == enu.WRONG_FIELD[1]
    assert truth["physical_field_F_I_D"] == enu.FIELD
