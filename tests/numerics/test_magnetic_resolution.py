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

from magnetic_resolution import fixed_face_noise_gain, resolution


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


def test_fixed_face_noise_matches_correlated_magnetic_noise_simulation():
    from magnetic_forward import ENGINE, FRAME, forward_magnetic
    from magnetic_likelihood import GaussianWhitener

    xyz = np.array([[-100., -60., 80.], [10., -30., 75.], [120., 20., 90.],
                    [-70., 100., 100.], [50., 130., 85.], [180., -80., 120.]])
    request = {"schema": "magnetic-prism-forward-request-1", "engine": ENGINE, "frame": dict(FRAME),
               "mesh": {"origin_m": np.array([-80., -80., -260.]), "hx_m": np.array([80., 100.]),
                        "hy_m": np.array([160.]), "hz_m": np.array([120., 140.]),
                        "active": np.ones(4, dtype=bool)}, "receivers_m": xyz,
               "susceptibility_si": np.zeros(4), "inducing_field": {"amplitude_nt": 49000.,
               "inclination_deg": 43., "declination_deg": -19.}}
    j = forward_magnetic(request)["linear_jacobian_nt_per_si"]*.01
    covariance = .09*(.25*np.ones((6, 6)) + .75*np.eye(6))
    white = GaussianWhitener("full_covariance", covariance, np.arange(6, dtype=np.int64))
    free = np.array([0, 2, 3], dtype=np.int64)
    penalty = np.array([[2., .2, 0., 0.], [.2, 2., .1, 0.], [0., .1, 1., .2], [0., 0., .2, 1.]])
    result = fixed_face_noise_gain(white.whiten(j), j[1::2], csr_matrix(penalty), .8, free)

    # Independently solve the correlated normal equations for repeated noise draws.
    rng = np.random.default_rng(761203)
    noise = np.linalg.cholesky(covariance) @ rng.normal(size=(6, 40000))
    jf = j[:, free]
    precision_j = np.linalg.solve(covariance, jf)
    h = jf.T @ precision_j + .8*penalty[np.ix_(free, free)]
    samples = np.zeros((4, noise.shape[1]))
    samples[free] = np.linalg.solve(h, precision_j.T @ noise)
    np.testing.assert_allclose(result["model_sd_q"], samples.std(axis=1), rtol=.025, atol=1e-14)
    predicted = j[1::2] @ samples
    np.testing.assert_allclose(result["prediction_signal_sd"], predicted.std(axis=1), rtol=.025, atol=1e-14)
    assert result["model_sd_q"][1] == 0.
    jw = np.linalg.solve(np.linalg.cholesky(covariance), jf)
    smoother = jw @ np.linalg.solve(h, jw.T)
    assert result["effective_fit_df"] == pytest.approx(np.trace(smoother))
    assert result["residual_noise_df"] == pytest.approx(np.linalg.norm(np.eye(6)-smoother, "fro")**2)


def test_fixed_face_noise_locked_and_invalid_inputs():
    j = np.eye(3, dtype=np.float64)
    locked = fixed_face_noise_gain(j, j, j, 1., np.empty(0, dtype=np.int64))
    np.testing.assert_array_equal(locked["model_sd_q"], np.zeros(3))
    np.testing.assert_array_equal(locked["prediction_signal_sd"], np.zeros(3))
    assert locked["effective_fit_df"] == 0. and locked["residual_noise_df"] == 3.
    free = np.arange(3, dtype=np.int64)
    with pytest.raises(ValueError, match="semidefinite"):
        fixed_face_noise_gain(j, j, -j, 1., free)
    with pytest.raises(ValueError, match="dimensions"):
        fixed_face_noise_gain(j, j[:, :2], j, 1., free)
    with pytest.raises(ValueError, match="free_indices"):
        fixed_face_noise_gain(j, j, j, 1., np.array([1, 1], dtype=np.int64))
