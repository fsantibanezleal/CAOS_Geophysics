"""Contract checks for Newton calibration without reading outer observations."""
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_exact_calibration as calibration
import magnetic_newton_matrix as matrix
from magnetic_candidate_matrix import BETAS, FOLDS, candidate_specs


def test_frozen_grid_and_development_only_entry():
    assert len(BETAS) == 8 and FOLDS == (0, 1, 2)
    assert len(candidate_specs()) == 16
    for fold, beta in ((-1, 1.), (True, 1.), (3, 1.), (0, 2.)):
        with pytest.raises(ValueError):
            calibration.fit_development(b'', fold, beta)


def test_sparse_receipt_uses_true_stationarity():
    solved = dict(status='converged', reason='irls_kkt', phi_engine=2., q=np.array([.1]),
        kkt_normalized=None, history=[dict(projected_gradient_inf=1e-8, gradient_limit=1e-6)],
        stages=[])
    result = matrix._adapt(dict(solver=solved, penalty='sparse_smallness', fit_rows=[1],
                                source_inventory={'source': 'identity'}))
    assert result['normalized_projected_gradient_inf'] == pytest.approx(1e-9)
    assert result['claims']['outer_evaluation_performed'] is False
