import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'data-pipeline'))
from magnetic_exact_preconditioned import verify_pins
from magnetic_preconditioned_solver import InitialGNMetric, workspace_bytes


def test_source_pins():
    digest, pins, previous = verify_pins()
    assert len(digest) == 64
    assert pins['previous_pins_sha256'] == hashlib.sha256(
        (ROOT / 'docs/design/features/m04-survey-inversion/exact-candidate-pins.json').read_bytes()
    ).hexdigest()
    assert 'simpeg.optimization' in previous['vendor']


def test_principal_face_inverse_and_cache():
    metric = InitialGNMetric.__new__(InitialGNMetric)
    metric.matrix = np.array([[4., 1., 0.], [1., 3., 1.], [0., 1., 2.]])
    metric.indices = metric.factor = None
    metric.factorizations = metric.actions = 0
    v = np.array([2., -3., 5.])
    free = np.array([0, 2], dtype=np.int64)
    result = metric.face(free) @ v
    expected = np.zeros(3)
    expected[free] = np.linalg.solve(metric.matrix[np.ix_(free, free)], v[free])
    np.testing.assert_allclose(result, expected)
    assert v @ result > 0
    metric.face(free) @ v
    assert metric.factorizations == 1 and metric.actions == 2
    metric.face(np.array([1, 2], dtype=np.int64)) @ v
    assert metric.factorizations == 2
    for invalid in (np.array([], dtype=np.int64), np.array([1, 1], dtype=np.int64),
                    np.array([3], dtype=np.int64), np.array([1.])):
        with pytest.raises(ValueError):
            metric.face(invalid)


def test_workspace_is_bounded():
    assert workspace_bytes(528, 144) > 8 * 528**2
    for n, m in ((0, 1), (2049, 1), (1, 4097)):
        with pytest.raises(ValueError):
            workspace_bytes(n, m)
