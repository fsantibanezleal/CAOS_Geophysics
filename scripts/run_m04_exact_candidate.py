"""Run one source-pinned M04 development fit and write a compact receipt."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
from magnetic_exact_candidate import fit_exact_candidate


def array_identity(array):
    if array is None:
        return None
    value = np.asarray(array)
    return dict(shape=list(value.shape), dtype=value.dtype.str,
                sha256=hashlib.sha256(value.tobytes(order='C')).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--request-sha256', required=True)
    parser.add_argument('--fold', type=int, choices=(0, 1, 2), required=True)
    parser.add_argument('--beta', type=float, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(Path('E:/_Temp').resolve()) or output.exists():
        parser.error('output must be a new file under E:/_Temp')
    with args.request.open('rb') as stream:
        raw = stream.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != args.request_sha256:
        parser.error('request identity or size mismatch')
    result = fit_exact_candidate(raw, args.fold, args.beta)
    solver = result.pop('solver')
    result['solver'] = {key: solver[key] for key in ('status', 'reason', 'iterations', 'phi_d',
                        'phi_m', 'phi_engine', 'kkt_normalized')}
    result['solver']['q'] = array_identity(solver['q'])
    result['solver']['trace'] = {key: array_identity(value) for key, value in solver['trace'].items()}
    with output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, sort_keys=True, separators=(',', ':'), allow_nan=False)
        stream.write('\n')
    print(json.dumps(result['solver'] | {'trace': 'hashes retained in receipt'}, sort_keys=True))


if __name__ == '__main__':
    main()
