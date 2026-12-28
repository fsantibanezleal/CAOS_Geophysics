"""Small controls for the M04 development mesh experiment."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("mesh_experiment", ROOT / "scripts/experiment_m04_development_mesh.py")
experiment = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(experiment)


def test_meshes_cover_same_domain():
    for name, factors in experiment.MESHES.items():
        bounds, volumes, faces = experiment.geometry(factors)
        assert len(bounds) == {"coarse": 192, "vertical": 384, "horizontal": 768}[name]
        assert np.sum(volumes) == pytest.approx(np.prod([sum(w) for w in experiment.WIDTHS]))
        assert all(distance > 0 for _, _, _, distance in faces)


def test_penalty_matches_face_oracle():
    _, volumes, faces = experiment.geometry((1, 1, 2))
    matrix = experiment.penalty_matrix(volumes, faces)
    q = np.linspace(0., 1., len(volumes))
    value, gradient = experiment.oracle.penalty(q, np.zeros_like(q), volumes, faces, experiment.LENGTHS)
    assert np.linalg.norm(matrix @ q)**2 == pytest.approx(value, rel=1e-12)
    assert np.allclose(2*matrix.T @ (matrix @ q), gradient, rtol=1e-11, atol=1e-12)


def test_bounded_fit_checks_original_gradient():
    a = np.array([[1., 0.], [0., 2.], [1., 1.]])
    q, result = experiment.fit_l2(a, np.array([-1., .6, -.2]), np.eye(2))
    assert result["certified"]
    assert q[0] == 0.
    assert result["normalized_projected_kkt"] <= 1e-12
