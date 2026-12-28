import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from magnetic_mixed_replay import _close, _project


def test_replay_exact_bound_projection():
    q = np.array([0., 10., 1e-15, 5.])
    assert _project(q, np.array([2., -3., 4., -5.]), np.zeros(4), np.full(4, 10.)) == 5.


def test_score_replay_rejects_changed_fields():
    assert _close({'score': 1.}, {'score': 1.})
    assert not _close({'score': 1.}, {'score': 1.01})
    assert not _close({'score': 1.}, {'other': 1.})
