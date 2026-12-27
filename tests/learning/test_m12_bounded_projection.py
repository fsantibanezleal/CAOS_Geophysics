import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("m12_box_study", ROOT / "scripts/run_m12_bounded_projection.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def test_cohort_seeds_are_disjoint_and_reproducible():
    prior = {start + i for count, start, _, _ in study.physics.COHORTS.values() for i in range(count)}
    prior |= {start + i for start in study.previous.SEED_BASES.values() for i in range(160)}
    prior |= {start + i for start in study.learned.SEED_BASES.values() for i in range(1200)}
    current = set()
    for name, start in study.SEEDS.items():
        seeds = set(range(start, start + study.COUNTS[name]))
        assert not seeds & (prior | current)
        current |= seeds
    ops = study.physics.operators()
    a, b = study.cohort("calibration", ops, True), study.cohort("calibration", ops, True)
    assert a["records"] == b["records"] and a["manifest_sha256"] == b["manifest_sha256"]
    np.testing.assert_array_equal(a["observed"], b["observed"])


def test_replay_comparison_rejects_changed_metrics():
    spec = importlib.util.spec_from_file_location("m12_box_verify", ROOT / "scripts/verify_m12_bounded_projection.py")
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    verifier.compare({"score": [1.0]}, {"score": [1.0]})
    with pytest.raises(ValueError, match="numeric mismatch"):
        verifier.compare({"score": [1.0]}, {"score": [1.1]})
