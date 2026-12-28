"""Refit the independently replayed selected M04 candidate on development rows."""
import argparse
import hashlib
import os
from pathlib import Path
import sys

for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
from magnetic_mixed_freeze import freeze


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
    receipt = freeze(raw, args.directory)
    print('refit', receipt['status'], receipt['selected'], receipt['receipt_sha256'])
    return 0 if receipt['status'] == 'converged' else 3


if __name__ == '__main__':
    raise SystemExit(main())
