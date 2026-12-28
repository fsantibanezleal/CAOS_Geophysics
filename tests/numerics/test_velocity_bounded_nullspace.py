import numpy as np
import pytest
from scipy.optimize import minimize, LinearConstraint, Bounds

from velocity_bounded_nullspace import LOWER, UPPER, project
from velocity_nullspace_refinement_v11 import nullspace_basis


def test_box_and_ray_constraints_match_independent_quadratic_program():
    a = np.array([[1., 1., 0., 0.], [0., 0., 1., 1.]])
    base = np.array([LOWER, UPPER, 0.0004, 0.0005])
    proposed = base + np.array([-0.0002, 0.0001, 0.0003, -0.0001])
    result, receipt = project(base, proposed, a)
    # Scale the independent QP to avoid an optimizer's absolute tolerance in s/m.
    target, origin = proposed * 1e4, base * 1e4
    qp = minimize(lambda x: .5 * np.sum((x - target)**2), origin,
                  jac=lambda x: x - target, method="SLSQP",
                  bounds=Bounds(LOWER*1e4, UPPER*1e4),
                  constraints=LinearConstraint(a, a @ origin, a @ origin),
                  options={"ftol": 1e-13, "maxiter": 200})
    assert qp.success
    np.testing.assert_allclose(result, qp.x / 1e4, atol=2e-11, rtol=0)
    np.testing.assert_allclose(a @ result, a @ base, atol=2e-11, rtol=0)
    assert np.all(result >= LOWER-1e-12) and np.all(result <= UPPER+1e-12)
    assert receipt["iterations"] > 0


def test_no_nullspace_and_invalid_basis():
    base = np.array([0.0004, 0.0005])
    result, _ = project(base, base + 1e-5, np.eye(2))
    np.testing.assert_allclose(result, base, atol=1e-12)
    with pytest.raises(ValueError, match="basis"):
        project(base, base, np.eye(2), np.eye(2))
    basis, _ = nullspace_basis(np.array([[1., 1.]]))
    with pytest.raises(ArithmeticError):
        project(base, base + np.array([1e-4, 0.]), np.array([[1., 1.]]), basis, max_iter=1)
