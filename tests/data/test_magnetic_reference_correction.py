import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from magnetic_reference_correction import COLUMNS, correct_reference_csv


def test_aligned_reference_correction_and_uncertainty():
    body = (','.join(COLUMNS)+'\n10,20,L1,flight,100,1,50020,50003,50000,49980,1,2,2,4\n').encode()
    result = correct_reference_csv(body, independent=True, reference='Aligned control')
    assert result['original_sha256'] == hashlib.sha256(body).hexdigest()
    assert result['rows'][0] == dict(line_id='L1',line_role='flight',easting=10,northing=20,sensor_height_m=100,
        sample_order=1,total_nt=50020,base_nt=50003,base_reference_nt=50000,main_field_nt=49980,
        total_sigma_nt=1,base_sigma_nt=2,base_reference_sigma_nt=2,main_field_sigma_nt=4,
        diurnal_nt=3,corrected_total_nt=50017,anomaly_nt=37,sigma_nt=5)
    with pytest.raises(ValueError):
        correct_reference_csv(body, independent=False, reference='Aligned control')
    with pytest.raises(ValueError):
        correct_reference_csv(body + body.splitlines()[1] + b'\n', independent=True, reference='Aligned control')


def test_cli_writes_new_receipt_without_overwriting(tmp_path):
    source, output = tmp_path/'source.csv', tmp_path/'result.json'
    source.write_text(','.join(COLUMNS)+'\n10,20,L1,flight,100,1,50020,50003,50000,49980,1,2,2,4\n', encoding='utf-8')
    script = Path(__file__).resolve().parents[2]/'data-pipeline/magnetic_reference_correction.py'
    command = [sys.executable, '-B', str(script), '--source', str(source), '--output', str(output), '--reference', 'Control', '--independent']
    subprocess.run(command, check=True, capture_output=True)
    original = output.read_bytes()
    assert json.loads(original)['rows'][0]['anomaly_nt'] == 37
    assert subprocess.run(command, capture_output=True).returncode != 0
    assert output.read_bytes() == original
