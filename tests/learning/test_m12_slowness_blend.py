from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import run_m12_slowness_blend as experiment  # noqa: E402


def test_scalar_calibration_recovers_known_slowness():
    base = np.full((2, 16, 16), 2000.)
    learned = np.full_like(base, 2500.)
    data = {"velocity": np.full_like(base, 2200.), "acquisition": ["A", "A"]}
    q = np.zeros((2, 256))
    q[0, 0], q[1, 1] = 10., 20.
    selection = experiment.select_alpha(data, base, learned, {"A": {"oracle": q}})
    expected = (1/2200 - 1/2000) / (1/2500 - 1/2000)
    assert selection["alpha"] == pytest.approx(expected)
    np.testing.assert_allclose(experiment.blend(base, learned, selection["alpha"]), 2200)


def test_guard_and_bounds():
    base = np.full((1, 16, 16), 2000.)
    learned = np.full_like(base, 2500.)
    data = {"velocity": base.copy(), "acquisition": ["A"]}
    q = np.ones((1, 256))
    assert experiment.select_alpha(data, base, learned, {"A": {"oracle": q}})["alpha"] == 0
    with pytest.raises(ValueError):
        experiment.blend(base, learned, 1.1)
    with pytest.raises(ValueError):
        experiment.blend(base, -learned, .5)


def test_seed_ranges_and_paired_bootstrap():
    seeds = [s for n, start, _ in experiment.COHORTS.values() for s in range(start, start+n)]
    assert len(seeds) == len(set(seeds))
    result = experiment.paired_ratio(np.array([1., 2., 3.]), np.array([2., 4., 6.]))
    assert result["ratio"] == .5 and result["ci95"] == [.5, .5]
