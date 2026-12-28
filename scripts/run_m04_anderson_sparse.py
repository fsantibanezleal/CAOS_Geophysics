"""Run one source-bound development sparse fit. Never open validation or outer scores."""
import argparse
import hashlib
import os
from pathlib import Path
import sys

for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
from magnetic_anderson_sparse import fit_development
from magnetic_survey_json import canonical, digest
from sources import local_data_root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--request-sha256', required=True)
    parser.add_argument('--fold', type=int, choices=(0, 1, 2), required=True)
    parser.add_argument('--beta', type=float, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if (not args.output.is_absolute() or local_data_root().resolve() not in output.parents
            or args.output.is_symlink() or output.exists()):
        parser.error('output must be a new external data-root file')
    with args.request.open('rb') as stream:
        raw = stream.read(16 * 1024**2 + 1)
    if len(raw) > 16 * 1024**2 or hashlib.sha256(raw).hexdigest() != args.request_sha256:
        parser.error('request size or SHA-256 mismatch')
    result = fit_development(raw, args.fold, args.beta)
    result['receipt_sha256'] = digest(result)
    with output.open('xb') as stream:
        stream.write(canonical(result))
    print(result['status'], result['reason'], result['receipt_sha256'])
    return 0 if result['status'] == 'converged' else 3


if __name__ == '__main__':
    raise SystemExit(main())
