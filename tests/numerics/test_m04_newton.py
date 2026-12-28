"""Small mathematical controls for the exact curvature and box KKT contract."""
from pathlib import Path
import sys
from time import monotonic

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_bounded_newton as newton
import magnetic_exact_newton as bridge
import physical_nonlinear_optimizer as native
from magnetic_inverse import MagneticQuantity
from magnetic_nonlinear_objective import ExactTotalObjective
from magnetic_optimizer_adapter import MagneticRegularizer


def objective():
    kernel = np.array([[400., 20.], [10., 200.], [80., -50.],
                       [100., 90.], [-60., 70.], [40., 120.]])
    field = np.array([20000., 1000., 40000.])
    norm = float(np.linalg.norm(field))
    op = MagneticQuantity(kernel, field, field / norm, norm, 'exact_total_anomaly_nT')
    mesh = dict(origin_m=np.array([0., 0., -100.]), hx_m=np.array([100., 100.]),
                hy_m=np.array([100.]), hz_m=np.array([100.]), active=np.ones(2, dtype=bool))
    reg = MagneticRegularizer(mesh, np.array([.2, .3]), np.array([10., 10., 10.]))
    return ExactTotalObjective(op, reg, np.array([1., 2.]),
        dict(kind='full_covariance', values=np.array([[2., .3], [.3, 1.]])), .1, 'a'*64, 'b'*64)


def test_source_pins():
    assert len(bridge.verify_pins()[0]) == 64


def test_curvature_and_directional_derivatives():
    obj = objective()
    q = np.array([.7, .6])
    lo, hi = np.zeros(2), np.full(2, 10.)
    audit = newton.derivative_audit(obj, q, lo, hi)
    assert audit['native_hessian_relative_error'] < 1e-10
    exact, gn = newton.dense_curvature(obj, q)
    np.testing.assert_allclose(exact, np.column_stack([obj.exact_hessian(q) @ v for v in np.eye(2)]),
                               rtol=1e-10, atol=1e-10)
    assert np.linalg.eigvalsh(gn).min() > 0


def test_box_stationarity_and_safeguard():
    obj = objective()
    lo, hi, start = np.zeros(2), np.full(2, .1), np.array([.05, .05])
    budget = native.NonlinearBudget(float(monotonic()+60), 250, 1024**3, 1024**3, 'b'*64)
    binding = native.NonlinearBinding('physical_nonlinear_optimizer.solve_bounded_nonlinear',
        native.SOURCE_SHA256, native.VENDOR_SOURCE_SHA256, 'a'*64, native.RUNTIME_EPOCH, native.POLICY)
    result = newton.solve(obj, lo, hi, start, budget, binding)
    assert result['status'] == 'converged', result
    _, g = obj.evaluate(result['q'], return_g=True)
    _, g0 = obj.evaluate(start, return_g=True)
    kkt = np.linalg.norm(native.feasible_gradient(result['q'], g, lo, hi), np.inf) / max(1., np.linalg.norm(g0, np.inf))
    assert kkt <= native.KKT_TOLERANCE
    factor, shift = newton.safeguarded_factor(np.diag([-1., 2.]), np.eye(2))
    assert shift is None or shift > 0.
    assert np.isfinite(factor).all()


def test_refuses_non_development_and_excess_workspace():
    with pytest.raises(ValueError, match='development_contract'):
        bridge.fit(b'', -1, 1.)
    with pytest.raises(ValueError):
        newton.workspace_bytes(2049, 1)
