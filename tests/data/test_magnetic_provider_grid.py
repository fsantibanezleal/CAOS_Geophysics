import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from magnetic_provider_grid import compare, verified

ROOT = Path(__file__).resolve().parents[2]


def test_pinned_provider_comparison_receipt():
    path = ROOT/'data/derived/field/amargosa/provider-grid-comparison-v1.json'
    body = path.read_bytes()
    assert hashlib.sha256(body).hexdigest() == '96f993a9cf98c0d4a2eec4f5dab2c7a8eb167830b21d03d5dd5be93c73ebfc09'
    receipt = json.loads(body)
    parent = ROOT/'data/derived/field/amargosa/amargosa-m03-20261111.json'
    assert receipt['parentResultSha256'] == hashlib.sha256(parent.read_bytes()).hexdigest()
    s = receipt['samples']
    d = np.array([v for row in s['difference_nt'] for v in row if v is not None])
    assert len(d) == receipt['compared'] == 2101
    assert np.mean(d) == pytest.approx(receipt['mean_nt'])
    assert np.sqrt(np.mean(d*d)) == pytest.approx(receipt['rmse_nt'])


def test_refuses_unbound_assets_and_frames(tmp_path):
    bad = tmp_path/'bad'
    bad.write_bytes(b'not a provider grid')
    with pytest.raises(ValueError, match='identity'):
        verified(bad, '0'*64, 100)
    with pytest.raises(ValueError, match='NAD27'):
        compare({'schema':'magnetic-flightline-process-result-2'}, bad, bad)
