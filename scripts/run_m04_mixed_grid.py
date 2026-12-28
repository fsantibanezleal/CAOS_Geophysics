"""Run or resume the frozen M04 development grid without opening outer scores."""
import argparse
import hashlib
import os
from pathlib import Path
import sys

for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
from magnetic_mixed_matrix import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--request-sha256', required=True)
    parser.add_argument('--directory', type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--cell', type=int, nargs=2, metavar=('BETA_INDEX', 'FOLD'))
    group.add_argument('--run', action='store_true')
    group.add_argument('--aggregate', action='store_true')
    args = parser.parse_args()
    with args.request.open('rb') as stream:
        raw = stream.read(16*1024**2 + 1)
    if len(raw) > 16*1024**2 or hashlib.sha256(raw).hexdigest() != args.request_sha256:
        parser.error('request identity or size mismatch')
    result = run(raw, args.directory, only=tuple(args.cell) if args.cell else None, aggregate=args.aggregate)
    if result is not None:
        print('selected', result['selected'])


if __name__ == '__main__':
    main()
