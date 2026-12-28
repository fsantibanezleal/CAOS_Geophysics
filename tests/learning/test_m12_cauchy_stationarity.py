import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import run_m12_cauchy_stationarity as study
from velocity_cauchy_stationarity import bounds, objective_gradient, solve
from velocity_split_concordant_edges import Inverse


def fixture_inverse():
    rng = np.random.default_rng(711)
    q = rng.uniform(0, 1, (128, 256))
    q *= 800 / q.sum(axis=1, keepdims=True)
    return Inverse(q, 100)


def test_gradient_and_feasible_descent():
    inv = fixture_inverse()
    rng = np.random.default_rng(712)
    q = rng.normal(0, .12, 256)
    y = rng.normal(0, .1, 128)
    direction = rng.normal(size=256)
    h = 1e-6
    f, grad, _ = objective_gradient(inv, q, y)
    plus = objective_gradient(inv, q + h * direction, y)[0]
    minus = objective_gradient(inv, q - h * direction, y)[0]
    assert np.isfinite(f)
    np.testing.assert_allclose((plus - minus) / (2 * h), grad @ direction, rtol=1e-6)
    picks = inv.matrix @ inv.s0 + .01 * y
    velocity, receipt = solve(inv, picks)
    x = 1000 * (1 / velocity.ravel() - inv.s0)
    lo, hi = bounds(inv)
    assert np.all(x >= lo - 1e-12) and np.all(x <= hi + 1e-12)
    assert np.all(np.diff(receipt["objective_trace"]) <= 1e-12)
    assert receipt["updates"] <= 40
    assert receipt["stop"] in ("stationary", "update_cap", "line_search_failed")


def test_seed_separation_and_sealed_confirmation():
    ranges = [set(range(start, start + count)) for count, start, _, _ in study.SPLITS.values()]
    assert all(not a & b for i, a in enumerate(ranges) for b in ranges[i + 1:])
    with pytest.raises(ValueError, match="sealed"):
        list(study.cases("reserved", {}))


def test_operator_rank_does_not_assume_full_identifiability():
    report = study.operator_report(np.array([[1., 0., 0.], [0., 1., 0.]]))
    assert report["rank"] == 2 and report["nullity"] == 1
