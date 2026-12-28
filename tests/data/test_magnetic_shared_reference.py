import math
import json
from pathlib import Path
import subprocess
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


def test_cli_includes_explicit_shared_reference(tmp_path):
    from magnetic_reference_correction import COLUMNS
    source, output = tmp_path / 'input.csv', tmp_path / 'output.json'
    source.write_text(','.join(COLUMNS) + '\n10,20,L1,flight,100,1,50020,50003,50000,49980,1,1,2,1\n'
                      '11,20,L1,flight,100,2,50022,50003,50000,49980,1,1,2,1\n', encoding='utf-8')
    script = Path(__file__).resolve().parents[2] / 'data-pipeline/magnetic_reference_correction.py'
    subprocess.run([sys.executable, '-B', str(script), '--source', str(source), '--output', str(output),
                    '--reference', 'test', '--independent', '--shared-base-reference'], check=True)
    assert json.loads(output.read_bytes())['sharedReference']['shared_mean_sigma_nt'] == pytest.approx(math.sqrt(5.5))
