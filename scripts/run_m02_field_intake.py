"""Seal, prepare or reproduce a local M02 supplied-field L2 handoff."""
import argparse
import csv
import os
from pathlib import Path
import sys

for variable in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))

import gravity_m02_field_intake as field
import gravity_survey_l2 as survey
import gravity_workflow_io as transport


def local(path, root, *, exists):
    if not path.is_absolute():
        raise ValueError('path: absolute external data path required')
    for part in (path, *path.parents):
        if part.is_symlink() or (hasattr(part, 'is_junction') and part.is_junction()):
            raise ValueError('path: links and junctions forbidden')
    resolved = path.resolve(strict=exists)
    if root not in resolved.parents:
        raise ValueError('path: must be below GEOPHYSICS_LOCAL_DATA_ROOT')
    return resolved


def read(path, root, limit):
    path = local(path, root, exists=True)
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError('input: bounded regular file required')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('input: byte limit exceeded')
    return raw


def write_new(path, root, raw):
    with local(path, root, exists=False).open('xb') as stream:
        stream.write(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ('seal', 'prepare', 'verify'):
        p = sub.add_parser(command)
        for key in ('metadata', 'geometry', 'evidence-dir'):
            p.add_argument('--' + key, required=True, type=Path)
        if command == 'seal':
            p.add_argument('--output', required=True, type=Path)
        else:
            for key in ('seal', 'acquisition', 'receipt'):
                p.add_argument('--' + key, required=True, type=Path)
            p.add_argument('--covariance', type=Path)
            p.add_argument('--archive', required=True, help='Flat .gza name under the data root')
    args = parser.parse_args(argv)
    try:
        root = transport.external_root(None, 'GEOPHYSICS_LOCAL_DATA_ROOT')
        metadata = read(args.metadata, root, 1_048_576)
        geometry = read(args.geometry, root, 4_194_304)
        meta = field.document(metadata)
        survey._keys(meta.get('evidence'), field.TOPICS, 'evidence')
        directory = local(args.evidence_dir, root, exists=True)
        records, artifacts = {}, {}
        for topic in field.TOPICS:
            digest = meta['evidence'][topic]
            survey._sha(digest, 'evidence.' + topic)
            records[topic] = read(directory/(digest + '.json'), root, 1_048_576)
            record = field.document(records[topic])
            survey._keys(record.get('attachments'), field.ATTACHMENTS[topic], topic + '.attachments')
            for role, attachment in record['attachments'].items():
                survey._sha(attachment, topic + '.' + role)
                if attachment not in artifacts:
                    artifacts[attachment] = read(directory/(attachment + '.bin'), root, 16_777_216)
        expected = field.seal(metadata, geometry, records, artifacts)
        if args.command == 'seal':
            write_new(args.output, root, expected)
            print('geometry sealed', field.sha(expected))
            return 0
        sealed = read(args.seal, root, 1_048_576)
        if sealed != expected:
            raise ValueError('seal: geometry or evidence changed; acquisition not opened')
        if args.command == 'prepare':
            receipt_path = local(args.receipt, root, exists=False)
            archive_path = transport._target(root, args.archive)
            if receipt_path == archive_path or receipt_path.exists() or archive_path.exists():
                raise FileExistsError('output already exists')
        acquisition = read(args.acquisition, root, 4_194_304)
        covariance = read(args.covariance, root, 8_388_608) if args.covariance else None
        request, receipt = field.prepare(metadata, geometry, sealed, records, artifacts, acquisition, covariance)
        if args.command == 'verify':
            stored = transport.read_archive(root, args.archive)
            if survey._digest(stored) != survey._digest(request) or read(args.receipt, root, 1_048_576) != receipt:
                raise ValueError('handoff: archive or receipt does not reproduce')
            print('verified', field.sha(receipt))
        else:
            temp = transport.external_root(None, 'GEOPHYSICS_LOCAL_TEMP_ROOT')
            transport.publish_archive(root, temp, args.archive, request)
            write_new(args.receipt, root, receipt)
            print('prepared for independent review', field.sha(receipt))
        return 0
    except (ValueError, TypeError, OSError, KeyError, OverflowError, csv.Error) as error:
        print('M02 field intake rejected:', error, file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
