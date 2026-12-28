import importlib.util
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("single_study", ROOT / "scripts/run_m12_single_pilot_edges.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
from velocity_single_pilot_edges import weights


@pytest.fixture(scope="module")
def setup():
    ops = study.common.physics.operators()
    inverse = study.Inverse(ops["A"]["oracle"], 100)
    picks = study.cohort("development", ops)[0][2]
    return inverse, picks


def test_partitions_are_fresh_and_shifted():
    ranges = [set(range(base, base + n)) for n, base, _, _ in study.SPLITS.values()]
    assert len(set.union(*ranges)) == sum(map(len, ranges))
    assert min(set.union(*ranges)) > 1300000
    assert set(study.SPLITS["joint"][2]).isdisjoint(study.SPLITS["development"][2])
    assert set(study.SPLITS["joint"][3]).isdisjoint(study.SPLITS["development"][3])


def test_single_matches_previous_control_and_infinity_identity(setup):
    inv, picks = setup
    actual, clip = study.predict(inv, picks, 0.05, "single")
    expected, expected_clip = inv.predict(picks, 0.05, "single")
    np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-8)
    assert clip == expected_clip
    baseline, _ = study.predict(inv, picks, float("inf"), "baseline")
    for arm in study.ARMS:
        result, _ = study.predict(inv, picks, float("inf"), arm)
        np.testing.assert_array_equal(result, baseline)


def test_iterative_updates_and_bounds(setup):
    inv, picks = setup
    for arm in study.ARMS:
        result, clip = study.predict(inv, picks, 0.025, arm)
        assert np.isfinite(result).all()
        assert result.min() >= 1400 and result.max() <= 4000
        assert 0 <= clip <= 1
    g = np.array([0., 0.025, 1.])
    np.testing.assert_allclose(weights(g, 0.025, "cauchy"), [1., 0.5, 0.15])
    np.testing.assert_allclose(weights(g, 0.025, "tv"), [1., 2**-0.5, 0.15])
    with pytest.raises(ValueError):
        study.predict(inv, picks, 0.04, "single")
    with pytest.raises(ValueError):
        study.predict(inv, np.full(128, np.nan), 0.025, "single")
