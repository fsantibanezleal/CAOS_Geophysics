"""Independent fixed-face resolution controls."""
import numpy as np


def test_sensitivity_norms_use_physical_units_and_full_covariance():
    from magnetic_likelihood import GaussianWhitener
    from magnetic_resolution import sensitivity_norms

    covariance = np.array([[4., 1.], [1., 2.]])
    white = GaussianWhitener("full_covariance", covariance, np.array([0, 1], dtype=np.int64))
    jac_q = np.array([[.02, .03], [.04, -.01]])
    physical, weighted = sensitivity_norms(jac_q, white, .01)
    j = jac_q / .01
    np.testing.assert_allclose(physical, np.sqrt(np.sum(j*j, axis=0)))
    np.testing.assert_allclose(weighted, np.sqrt(np.diag(j.T @ np.linalg.solve(covariance, j))))
    assert not np.allclose(weighted, np.sqrt(np.sum(j*j / np.diag(covariance)[:, None], axis=0)))
import pytest
from scipy.sparse import csr_matrix

from magnetic_resolution import resolution


def test_free_face_matches_independent_perturbation():
    rng = np.random.default_rng(42)
    j = rng.normal(size=(11, 9))
    r = rng.normal(size=(13, 9))
    penalty = r.T @ r + np.eye(9)
    free = np.array([0, 2, 3, 5, 7, 8], dtype=np.int64)
    result = resolution(j, csr_matrix(penalty), .7, free)
    expected = np.zeros((9, 9))
    jf = j[:, free]
    # Independently solve the perturbed least-squares system for each cell.
    for k in range(9):
        rhs = jf.T @ j[:, k]
        expected[free, k] = np.linalg.solve(jf.T @ jf + .7 * penalty[np.ix_(free, free)], rhs)
    np.testing.assert_allclose(result["matrix"], expected, atol=1e-13)
    np.testing.assert_allclose(result["point_spread"], expected[:, result["selected_indices"]], atol=1e-13)
    np.testing.assert_allclose(result["diagonal"], np.diag(expected), atol=1e-13)
    root = np.linalg.cholesky(penalty[np.ix_(free, free)]).T
    stacked = np.vstack((jf, np.sqrt(.7) * root))
    np.testing.assert_allclose(result["singular_values"], np.linalg.svd(stacked, compute_uv=False))
    np.testing.assert_array_equal(result["matrix"][[1, 4, 6]], 0)


def test_large_resolution_only_selected_columns_and_all_bound():
    j = np.eye(65, dtype=np.float64)
    result = resolution(j, np.eye(65), 1., np.arange(65, dtype=np.int64))
    assert result["matrix"] is result["diagonal"] is result["singular_values"] is None
    np.testing.assert_allclose(result["point_spread"], .5 * j[:, result["selected_indices"]])
    locked = resolution(j[:2, :3].copy(), np.eye(3), 1., np.empty(0, dtype=np.int64))
    np.testing.assert_array_equal(locked["matrix"], 0.)
    assert locked["singular_values"] is None


@pytest.mark.parametrize("free", [[1, 1], [2, 0], [-1], [3]])
def test_rejects_invalid_free_face(free):
    with pytest.raises(ValueError, match="free_indices"):
        resolution(np.eye(3), np.eye(3), 1., np.array(free, dtype=np.int64))


def test_rejects_indefinite_or_nonfinite_objective():
    with pytest.raises(ValueError, match="positive-definite"):
        resolution(np.zeros((2, 2)), -np.eye(2), 1., np.arange(2, dtype=np.int64))
    with pytest.raises(ValueError, match="jacobian_w"):
        resolution(np.array([[np.nan]]), np.eye(1), 1., np.array([0], dtype=np.int64))
