import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.linalg import cho_solve

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import run_m12_observable_spectral as study
from velocity_observable_spectral import ObservableSpectral
from velocity_split_concordant_edges import Inverse


def test_zero_shrinkage_matches_quadratic_and_null_component_is_fixed():
    rng = np.random.default_rng(713)
    q = rng.uniform(0, 1, (128, 256))
    q *= 800 / q.sum(axis=1, keepdims=True)
    inv = Inverse(q, 100)
    h = .01 * np.eye(256) + 100 * study.common.physics._difference_gram()
    model = ObservableSpectral(inv, h)
    picks = q @ inv.s0 + rng.normal(0, .001, 128)
    coeff, count = model.coefficients(picks, threshold=0)
    actual = model.inverse_root @ (model.v @ coeff)
    expected = cho_solve(inv.full, inv.b.T @ inv._rhs(picks))
    np.testing.assert_allclose(actual, expected, rtol=1e-7, atol=1e-10)
    assert count == len(model.d)
    truth = (1 / inv.s0).reshape(16, 16)
    assert model.error_components(truth, picks)["null_squared"] == model.error_components(truth, picks, 0)["null_squared"]
    with pytest.raises(ValueError):
        model.coefficients(picks, threshold=-1)


def test_confirmation_is_sealed_and_seeds_disjoint():
    ranges = [set(range(start, start + count)) for count, start, _, _ in study.SPLITS.values()]
    assert all(not a & b for i, a in enumerate(ranges) for b in ranges[i + 1:])
    with pytest.raises(ValueError, match="sealed"):
        list(study.cases("reserved", {}))
