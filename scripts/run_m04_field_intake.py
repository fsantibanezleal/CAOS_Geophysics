"""Local field intake. Seal geometry before supplying measurement bytes."""
import argparse
import json
import os
from pathlib import Path
import sys

for variable in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
import magnetic_field_intake as field
from magnetic_final_refit import _safe_data_path, _write_once


def read(path, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError('input must be a bounded regular file')
    with path.open('rb') as stream:
        data = stream.read(limit+1)
    if len(data) > limit:
        raise ValueError('input exceeds byte limit')
    return data


def write_new(path, data):
    path = _safe_data_path(path, must_exist=False)
    with path.open('xb') as stream:
        stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ('seal', 'assess', 'prepare', 'verify', 'calibrate', 'evaluate', 'verify-evaluation'):
        p = sub.add_parser(command)
        p.add_argument('--metadata', type=Path, required=True)
        if command in ('seal', 'prepare', 'verify', 'calibrate', 'evaluate', 'verify-evaluation'):
            p.add_argument('--geometry', type=Path, required=True)
        if command == 'seal':
            p.add_argument('--output', type=Path, required=True)
        else:
            p.add_argument('--evidence', type=Path, required=True)
            p.add_argument('--evidence-dir', type=Path, required=True)
        if command in ('prepare', 'verify', 'calibrate', 'evaluate', 'verify-evaluation'):
            p.add_argument('--seal', type=Path, required=True)
            p.add_argument('--acquisition', type=Path, required=True)
            p.add_argument('--covariance', type=Path)
            p.add_argument('--directory', type=Path, required=True)
        if command in ('calibrate', 'evaluate', 'verify-evaluation'):
            p.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    meta = read(args.metadata, 1_048_576)
    if args.command == 'seal':
        result = field.seal(meta, read(args.geometry, 4_194_304))
        write_new(args.output, result)
        print('geometry sealed', field.sha(result))
        return
    evidence = read(args.evidence, 1_048_576)
    if args.command == 'assess':
        print(json.dumps(field.assess(meta, evidence, args.evidence_dir), sort_keys=True))
        return
    geometry = read(args.geometry, 4_194_304)
    seal = read(args.seal, 1_048_576)
    field.verify_seal(meta, geometry, seal)
    assessment = field.assess(meta, evidence, args.evidence_dir)
    if assessment['blockers']:
        raise ValueError('field evidence blocked: ' + ','.join(assessment['blockers']))
    # Measurement and covariance files are opened only after the seal check.
    acquisition = read(args.acquisition, 4_194_304)
    covariance = read(args.covariance, 8_388_608) if args.covariance else None
    request, receipt = field.prepare(meta, geometry, seal, acquisition, evidence,
                                    args.evidence_dir, covariance)
    normalized = field.normalized_observations(meta, acquisition, covariance is not None)
    directory = _safe_data_path(args.directory, must_exist=args.command != 'prepare')
    if args.command != 'prepare':
        if (read(directory/'request.json', 8_388_608) != request
                or read(directory/'observations.csv', 4_194_304) != normalized
                or read(directory/'field-intake.json', 1_048_576) != receipt):
            raise ValueError('field intake reproduction mismatch')
        if args.command == 'calibrate':
            from magnetic_field_workflow import calibrate
            result = calibrate(directory/'request.json', directory/'observations.csv',
                               directory/'field-intake.json', args.output_dir)
            print(json.dumps(result, sort_keys=True))
            return 0 if result['status'] == 'development_frozen' else 3
        if args.command in ('evaluate', 'verify-evaluation'):
            from magnetic_field_workflow import evaluate
            result = evaluate(directory/'request.json', directory/'observations.csv',
                              directory/'field-intake.json', args.output_dir,
                              verify_only=args.command == 'verify-evaluation')
            print(json.dumps(result, sort_keys=True))
            return 0 if result['status'] == 'complete' else 3
        print('verified', field.sha(receipt))
    else:
        directory.mkdir(exist_ok=False)
        write_new(directory/'request.json', request)
        write_new(directory/'observations.csv', normalized)
        write_new(directory/'field-intake.json', receipt)
        print('prepared for independent review', field.sha(receipt))


if __name__ == '__main__':
    sys.exit(main())
