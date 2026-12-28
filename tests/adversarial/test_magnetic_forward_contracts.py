"""Adversarial M04 prism contract controls; no inverse or field claim follows."""

from decimal import Decimal, localcontext
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
import magnetic_forward as op


def request():
    return {
        "schema": "magnetic-prism-forward-request-1",
        "engine": op.ENGINE,
        "frame": {"kind": "local_cartesian", "axes": ("east", "north", "up"),
                  "length_unit": "m", "vertical_positive": "up"},
        "mesh": {"origin_m": np.array([-50., -40., -120.]),
                 "hx_m": np.array([100.]), "hy_m": np.array([80.]),
                 "hz_m": np.array([120.]), "active": np.array([True])},
        "receivers_m": np.array([[0., 0., 100.], [170., 30., 120.], [-100., 160., 240.]]),
        "susceptibility_si": np.array([.03]),
        "inducing_field": {"amplitude_nt": 50000., "inclination_deg": 60., "declination_deg": 12.},
    }


def test_adversarial_P04_01_closed_schema_precedes_snapshot(monkeypatch):
    candidate = request()
    candidate["invented_default"] = True
    monkeypatch.setattr(op, "_snapshot", lambda *a: pytest.fail("snapshot ran before schema refusal"))
    with pytest.raises(ValueError, match="exact declared keys"):
        op.forward_magnetic(candidate)


def test_adversarial_P04_02_permuted_rows_keep_identity():
    candidate = request()
    candidate["mesh"]["hx_m"] = np.array([100., 100.])
    candidate["mesh"]["active"] = np.array([False, True])
    order = [2, 0, 1]
    candidate["receivers_m"] = candidate["receivers_m"][order].copy()
    before = candidate["receivers_m"].copy()
    result = op.forward_magnetic(candidate)
    np.testing.assert_array_equal(result["geometry"]["active_indices"], [1])
    np.testing.assert_array_equal(result["geometry"]["receivers_m"], before)
    np.testing.assert_array_equal(candidate["receivers_m"], before)
    assert not np.shares_memory(result["geometry"]["receivers_m"], candidate["receivers_m"])


def test_adversarial_P04_03_closed_volume_boundary_refuses(monkeypatch):
    candidate = request()
    candidate["receivers_m"][0] = [50., 0., 0.]  # exact east face of the complete tensor
    monkeypatch.setattr(op, "_runtime", lambda: pytest.fail("engine/runtime reached before face refusal"))
    with pytest.raises(ValueError, match="strictly outside closed full source box"):
        op.forward_magnetic(candidate)


def test_adversarial_P04_04_missing_field_direction_refuses(monkeypatch):
    candidate = request()
    del candidate["inducing_field"]["declination_deg"]
    monkeypatch.setattr(op, "_snapshot", lambda *a: pytest.fail("snapshot ran before field refusal"))
    with pytest.raises(ValueError, match="exact declared keys"):
        op.forward_magnetic(candidate)


def test_adversarial_P04_05_runtime_mismatch_refuses(monkeypatch):
    candidate = request()
    monkeypatch.setattr(op.simpeg, "__version__", "0.0-unreviewed")
    with pytest.raises(RuntimeError, match="required loaded package versions differ"):
        op.forward_magnetic(candidate)


def test_adversarial_P04_06_tiny_magnitude_is_not_rounded_to_zero():
    amplitude = 50000.0
    background = np.array([0., amplitude, 0.])
    components = np.array([[1e-4, 0., 0.]])
    actual = op._exact_magnitude(background, components, amplitude)[0]
    with localcontext() as ctx:
        ctx.prec = 80
        exact = sum((Decimal.from_float(float(background[i]))+
                     Decimal.from_float(float(components[0, i])))**2 for i in range(3)).sqrt()
        exact -= Decimal.from_float(amplitude)
        observed = Decimal.from_float(float(actual))
        assert exact > 0 and actual != 0
        assert abs(observed-exact) <= Decimal("2e-8")*abs(exact)


def test_adversarial_P04_07_field_change_changes_response():
    north = request()
    east = request()
    north["inducing_field"]["inclination_deg"] = 0.0
    north["inducing_field"]["declination_deg"] = 0.0
    east["inducing_field"]["inclination_deg"] = 0.0
    east["inducing_field"]["declination_deg"] = 90.0
    a = op.forward_magnetic(north)["field_components_nt"]
    b = op.forward_magnetic(east)["field_components_nt"]
    assert not np.allclose(a, b, rtol=1e-10, atol=1e-10)


def test_adversarial_P04_08_forward_result_does_not_claim_induced_validity():
    result = op.forward_magnetic(request())
    state = result["linearization"]
    assert state["interpretation"] == "uniform-induced-no-self-demagnetization"
    assert state["field_source_verified"] is False
    assert state["full_method_accepted"] is False
    assert state["host_approved"] is False


def test_adversarial_P04_09_malformed_kernel_refuses(monkeypatch):
    class MalformedSimulation:
        def __init__(self, *args, **kwargs):
            self.G = np.zeros((1, 1), dtype=np.float64)

    monkeypatch.setattr(op.magnetics.simulation, "Simulation3DIntegral", MalformedSimulation)
    with pytest.raises(RuntimeError, match="ordinary induced magnetic evaluation failed") as failure:
        op.forward_magnetic(request())
    assert isinstance(failure.value.__cause__, RuntimeError)
    assert "malformed component sensitivity matrix" in str(failure.value.__cause__)


def test_adversarial_P04_10_forward_claims_stay_false():
    result = op.forward_magnetic(request())
    claims = result["linearization"]
    assert {key: claims[key] for key in ("field_source_verified", "full_method_accepted", "host_approved")} == {
        "field_source_verified": False, "full_method_accepted": False, "host_approved": False,
    }
