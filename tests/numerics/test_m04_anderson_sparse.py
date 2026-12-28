"""Bounded mixing controls, not field or predictive evidence."""
from pathlib import Path
import sys
from time import monotonic
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_anderson_sparse as mixing


def test_mixing_keeps_feasible_objective_decreasing_candidate():
    objective = SimpleNamespace(components=lambda q: dict(phi_d=float((q[0]-1.)**2)))
    frozen = SimpleNamespace(source=SimpleNamespace(
        evaluate_sparse=lambda q, eps: dict(true_fixed_epsilon_psi=0.)))
    lo, hi = np.array([0.]), np.array([1.])
    memory = []
    q = np.array([0.])
    for x in (.2, .4, .6, .8, .9):
        plain = np.array([x])
        selected, _ = mixing.accelerate(objective, frozen, q, plain, lo, hi, .1, 1.,
                                         monotonic()+60., memory)
        assert np.all((selected >= lo) & (selected <= hi))
        assert objective.components(selected)['phi_d'] <= objective.components(plain)['phi_d']
        assert len(memory) <= 4
        q = plain


def test_only_frozen_development_folds_and_betas():
    for fold, beta in ((-1, 1.), (True, 1.), (3, 1.), (0, 2.)):
        with pytest.raises(ValueError, match='development_contract'):
            mixing.fit_development(b'', fold, beta)
