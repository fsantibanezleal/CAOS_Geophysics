import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from magnetic_shared_reference import shared_base_reference


def test_common_reference_does_not_average_away():
    row = dict(base_reference_nt=50000, base_reference_sigma_nt=2, total_sigma_nt=1,
               base_sigma_nt=1, main_field_sigma_nt=1, sigma_nt=math.sqrt(7), anomaly_nt=10)
    result = shared_base_reference([row, {**row, 'anomaly_nt': 12}])
    assert result['mean_nt'] == 11
    assert result['shared_mean_sigma_nt'] == pytest.approx(math.sqrt(5.5))
    assert result['incorrectly_independent_mean_sigma_nt'] == pytest.approx(math.sqrt(3.5))
    with pytest.raises(ValueError):
        shared_base_reference([row, {**row, 'base_reference_nt': 49999}])
