import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import run_m12_slowness_control_blend as study


def test_blend_is_linear_in_slowness_and_respects_bounds():
    a, b = np.array([1400., 2800.]), np.array([2000., 4000.])
    np.testing.assert_allclose(study.blend(a, b, 0), a)
    np.testing.assert_allclose(study.blend(a, b, 1), b)
    v = study.blend(a, b, .3)
    np.testing.assert_allclose(1 / v, .7 / a + .3 / b)
    assert np.all((v >= a) & (v <= b))
    with pytest.raises(ValueError):
        study.blend(a, b, 1.1)


def test_selection_requires_both_development_conditions():
    scores = {str(a): [10., 2.] for a in study.ALPHAS}
    scores["0.1"] = [9., 2.]
    scores["0.2"] = [11., 1.]
    assert study.select_alpha(scores) == 0
    scores["0.3"] = [10., 1.8]
    scores["0.4"] = [9., 1.8]
    assert study.select_alpha(scores) == .3


def test_reserved_and_pilot_seed_ranges_are_disjoint():
    ranges = [set(range(start, start + count)) for count, start, _, _ in study.SPLITS.values()]
    assert all(not a & b for i, a in enumerate(ranges) for b in ranges[i + 1:])
