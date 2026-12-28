"""Run one frozen M04 Newton development cell, aggregate, or freeze a selected refit."""
import argparse
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
from magnetic_newton_matrix import run_newton_matrix
from magnetic_newton_freeze import freeze_exact, verify_matrix
from sources import local_data_root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--request-sha256', required=True)
    parser.add_argument('--directory', type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--cell', type=int, nargs=2, metavar=('BETA_INDEX', 'FOLD'))
    group.add_argument('--aggregate', action='store_true')
    group.add_argument('--run', action='store_true', help='resume all frozen cells sequentially')
    group.add_argument('--freeze', action='store_true')
    args = parser.parse_args()
    root = local_data_root()
    directory = args.directory.resolve()
    if not args.directory.is_absolute() or root not in directory.parents:
        parser.error('directory must be under the external data root')
    with args.request.open('rb') as stream:
        raw = stream.read(16*1024*1024 + 1)
    if len(raw) > 16*1024*1024 or hashlib.sha256(raw).hexdigest() != args.request_sha256:
        parser.error('request identity or size mismatch')
    if args.cell is not None:
        result = run_newton_matrix(raw, directory, only=tuple(args.cell))
        cell = result['cell']
        print('cell', cell['beta'], cell['fold'],
              {k: v['metric']['status'] for k, v in cell['candidates'].items()})
    elif args.run:
        result = run_newton_matrix(raw, directory)
        print('selected', result['selected'])
    elif args.aggregate:
        from magnetic_candidate_matrix import BETAS, FOLDS
        if any(not (directory / f'beta-{i:02d}-fold-{f}.json').is_file()
               for i in range(len(BETAS)) for f in FOLDS):
            parser.error('all frozen cells must exist before aggregation')
        result = run_newton_matrix(raw, directory)
        print('selected', result['selected'])
    else:
        _, selected, _ = verify_matrix(raw, directory)
        output = directory / f"final-refit-{selected['id']}.json"
        if output.exists():
            parser.error('refit receipt already exists')
        result = freeze_exact(raw, directory, output)
        print('refit', result['status'], output)


if __name__ == '__main__':
    main()
