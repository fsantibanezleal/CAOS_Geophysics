"""Bounded grid controls without running scientific fits."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_mixed_matrix as matrix


def test_external_directory_only(tmp_path, monkeypatch):
    monkeypatch.setenv('GEOPHYSICS_LOCAL_DATA_ROOT', str(tmp_path / 'data'))
    with pytest.raises(ValueError, match='external data-root'):
        matrix._directory(tmp_path / 'outside')
    assert matrix._directory(tmp_path / 'data' / 'grid') == (tmp_path / 'data' / 'grid').resolve()


def test_sparse_summary_preserves_original_gate():
    result = dict(status='converged', reason='irls_kkt', source_inventory={}, stages=[],
                  history=[dict(projected_gradient_inf=2e-5, gradient_limit=3e-5)])
    fit = matrix._sparse_fit(result, [1.], [0])
    assert fit['normalized_projected_gradient_inf'] == pytest.approx(2e-5 / 300.)
    assert not fit['claims']['method_accepted']
