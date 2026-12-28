"""Mathematical controls for the sparse surrogate difference and box gate."""
from pathlib import Path
import sys
from time import monotonic

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_stable_newton as stable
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
    reg = MagneticRegularizer(mesh, np.array([.2, .3]), np.array([10., 10., 10.]),
                              'sparse', .1, np.array([.7, .6]))
    return ExactTotalObjective(op, reg, np.array([1., 2.]),
        dict(kind='full_covariance', values=np.array([[2., .3], [.3, 1.]])), .1, 'a'*64, 'b'*64)


def test_difference_matches_full_objective_and_small_step_derivative():
    obj = objective()
    q = np.array([.7, .6])
    phi, gradient = obj.evaluate(q, return_g=True)
    candidate = np.array([.4, .8])
    assert stable.difference(obj, q, candidate, gradient) == pytest.approx(
        obj.evaluate(candidate)-phi, rel=2e-11, abs=1e-10)
    candidate = q + np.array([1e-11, -2e-11])
    assert stable.difference(obj, q, candidate, gradient) == pytest.approx(
        gradient @ (candidate-q), rel=1e-7, abs=1e-20)


def test_sparse_solve_preserves_original_box_kkt():
    obj = objective()
    lo, hi, start = np.zeros(2), np.full(2, .1), np.array([.05, .05])
    budget = native.NonlinearBudget(float(monotonic()+60), 250, 1024**3, 1024**3, 'b'*64)
    binding = native.NonlinearBinding('physical_nonlinear_optimizer.solve_bounded_nonlinear',
        native.SOURCE_SHA256, native.VENDOR_SOURCE_SHA256, 'a'*64, native.RUNTIME_EPOCH, native.POLICY)
    result = stable.solve(obj, lo, hi, start, budget, binding)
    assert result['status'] == 'converged', result
    _, g = obj.evaluate(result['q'], return_g=True)
    _, g0 = obj.evaluate(start, return_g=True)
    kkt = np.linalg.norm(native.feasible_gradient(result['q'], g, lo, hi), np.inf) / max(1., np.linalg.norm(g0, np.inf))
    assert kkt <= native.KKT_TOLERANCE
    assert np.all((result['q'] >= lo) & (result['q'] <= hi))
