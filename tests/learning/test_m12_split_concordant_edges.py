import importlib.util
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("split_study", ROOT / "scripts/run_m12_split_concordant_edges.py")
study = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = study
spec.loader.exec_module(study)


@pytest.fixture(scope="module")
def ops():
    return study.physics.operators()


def test_frozen_seed_namespaces_and_shifts():
    ranges = [set(range(base, base + n)) for n, base, _, _ in study.SPLITS.values()]
    assert sum(map(len, ranges)) == len(set.union(*ranges))
    assert min(set.union(*ranges)) > 1000000
    assert set(study.SPLITS["joint"][2]).isdisjoint(study.SPLITS["development"][2])
    assert set(study.SPLITS["joint"][3]).isdisjoint(study.SPLITS["development"][3])


def test_baseline_matches_canonical_clipped_inverse(ops):
    case = study.cohort("development", ops)[0]
    record, truth, picks = case
    layout = record["layout"]
    inv = study.Inverse(ops[layout]["oracle"], 100)
    expected = study.physics.classical_predict(
        {"velocity": truth[None], "observed": picks[None], "acquisition": np.array([layout])},
        {layout: {"cell": ops[layout]["oracle"]}}, 100)[0]
    actual, _ = inv.predict(picks, float("inf"))
    np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-8)
    for arm in study.ARMS:
        result, _ = inv.predict(picks, float("inf"), arm)
        np.testing.assert_array_equal(result, actual)


def test_weighted_normal_equation_and_bounds(ops):
    inv = study.Inverse(ops["A"]["oracle"], 100)
    rng = np.random.default_rng(17)
    weights = rng.uniform(0.15, 1, len(inv.i))
    d = np.zeros((len(inv.i), 256))
    d[np.arange(len(d)), inv.i] = -1
    d[np.arange(len(d)), inv.j] = 1
    rhs = rng.normal(size=256)
    q = inv._weighted(rhs, weights)
    np.testing.assert_allclose((inv.gram + 100 * d.T @ (weights[:, None] * d)) @ q,
                               rhs, rtol=1e-8, atol=1e-8)
    for arm in study.ARMS:
        picks = study.cohort("development", ops)[0][2]
        v, clip = inv.predict(picks, 0.05, arm)
        assert np.isfinite(v).all() and v.min() >= 1400 and v.max() <= 4000
        assert 0 <= clip <= 1
    with pytest.raises(ValueError):
        inv.predict(np.full(128, np.nan), 0.05)
    with pytest.raises(ValueError):
        inv.predict(np.ones(128), 0.03)


def test_paired_intervals_keep_identity():
    x = np.array([1., 2., 3., 4.])
    assert study.interval(x, x) == [1., 1.]
    assert study.interval(x * 0.5, x) == [0.5, 0.5]
