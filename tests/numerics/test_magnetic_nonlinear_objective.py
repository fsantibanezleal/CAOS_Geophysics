import numpy as np
import pytest
from time import monotonic
from pathlib import Path

from magnetic_inverse import MagneticQuantity
from magnetic_nonlinear_objective import ExactTotalObjective, solve_exact_total
from magnetic_optimizer_adapter import MagneticRegularizer
from magnetic_exact_fold import fit_exact_total


def test_exact_total_gradient_and_gauss_newton():
    kernel = np.array([[400., 20.], [10., 200.], [80., -50.],
                       [100., 90.], [-60., 70.], [40., 120.]])
    field = np.array([20000., 1000., 40000.])
    norm = float(np.linalg.norm(field))
    operator = MagneticQuantity(kernel, field, field / norm, norm, "exact_total_anomaly_nT")
    mesh = {"origin_m": np.array([0., 0., -100.]), "hx_m": np.array([100., 100.]),
            "hy_m": np.array([100.]), "hz_m": np.array([100.]), "active": np.ones(2, dtype=bool)}
    reg = MagneticRegularizer(mesh, np.array([.2, .3]), np.array([10., 10., 10.]))
    objective = ExactTotalObjective(operator, reg, np.array([1., 2.]),
        {"kind": "full_covariance", "values": np.array([[2., .3], [.3, 1.]])}, .1,
        "a" * 64, "b" * 64)
    q = np.array([.7, .6])
    phi, gradient, gn = objective.evaluate(q, True, True)
    h = 1e-4
    for i in range(2):
        d = np.eye(2)[i] * h
        numerical = (objective.evaluate(q + d) - objective.evaluate(q - d)) / (2 * h)
        assert gradient[i] == pytest.approx(numerical, rel=2e-5, abs=1e-7)
    v = np.array([.5, -.3])
    assert phi >= 0 and v @ (gn @ v) >= 0
    gp = objective.evaluate(q + h * v, return_g=True)[1]
    gm = objective.evaluate(q - h * v, return_g=True)[1]
    np.testing.assert_allclose(objective.exact_hessian(q) @ v, (gp - gm) / (2 * h),
                               rtol=2e-5, atol=1e-7)
    result = solve_exact_total(objective, np.zeros(2), np.full(2, 10.), q,
        deadline=float(monotonic() + 60), steps=100,
        resource_limit_bytes=1024**3, admitted_bytes=1024**3)
    assert result["status"] == "converged", result["reason"]
    from magnetic_bounded_gn import solve_bounded_gn
    bounded = solve_bounded_gn(objective, np.zeros(2), np.full(2, 10.), q,
        deadline=float(monotonic() + 60), steps=100, resource_limit_bytes=1024**3)
    assert bounded["status"] == "converged", bounded["reason"]
    assert objective.evaluate(bounded["q"]) <= phi
    assert objective.evaluate(result["q"]) < phi


def test_exact_fold_refuses_affine_source_before_build():
    raw = (Path(__file__).parents[1] / "fixtures/magnetic_survey/generated/requests/S2-A-linear_tmi_nT.json").read_bytes()
    with pytest.raises(ValueError, match="eligible exact-total"):
        fit_exact_total(raw, 0, 1.)


def test_exact_total_development_fold_reaches_original_kkt():
    raw = (Path(__file__).parents[1] / "fixtures/magnetic_survey/generated/requests/S2-A-exact_total_anomaly_nT.json").read_bytes()
    result = fit_exact_total(raw, 0, 1.)
    solved = result["solver"]
    assert solved["status"] == "converged", solved["reason"]
    assert solved["kkt_normalized"] <= 1e-8
    assert np.isfinite(result["residual_observed_minus_predicted_nT"]).all()
    assert result["outer_evaluation_performed"] is False
    assert result["method_accepted"] is False
    sparse = fit_exact_total(raw, 0, 1., penalty="sparse_smallness", l2_result=result)
    assert sparse["solver"]["status"] == "converged", sparse["solver"]["reason"]
    assert len(sparse["solver"]["stages"]) == 8
    assert all(row["monotonicity_pass"] for row in sparse["solver"]["history"])
    with pytest.raises(ValueError, match="same-source"):
        fit_exact_total(raw, 1, 1., penalty="sparse_smallness", l2_result=result)
