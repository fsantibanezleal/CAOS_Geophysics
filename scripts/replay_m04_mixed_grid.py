"""Replay saved development models, gradients and selection without refitting."""
import argparse
import hashlib
import os
from pathlib import Path
import sys

for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
from magnetic_candidate_matrix import _canonical, _receipt_with_hash
from magnetic_mixed_matrix import _directory
from magnetic_mixed_replay import replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--request-sha256', required=True)
    parser.add_argument('--directory', type=Path, required=True)
    args = parser.parse_args()
    with args.request.open('rb') as stream:
        raw = stream.read(16*1024**2 + 1)
    if len(raw) > 16*1024**2 or hashlib.sha256(raw).hexdigest() != args.request_sha256:
        parser.error('request identity or size mismatch')
    directory = _directory(args.directory)
    output = directory/'independent-replay.json'
    if output.exists():
        parser.error('replay receipt already exists')
    receipt = _receipt_with_hash(replay(raw, directory))
    with output.open('xb') as stream:
        stream.write(_canonical(receipt) + b'\n')
    print('replayed', len(receipt['audits']), 'fits, selected', receipt['selected'], receipt['receipt_sha256'])


if __name__ == '__main__':
    main()
