"""Independently verify the retained Poncha inventory against original bytes.

Read-only. Magnetic columns are hashed as opaque bytes and never decoded for
scoring. This verifies custody, not field eligibility or holdout independence.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile


ARCHIVE_SHA256 = '1a1733325160f30c4b8fb74c6bae0f949f104f08849d0f4ad5e97932105df681'
REPORT_SHA256 = '80119117ade11d4c50695f56635b10219b786159cfb60cf4421ea86d758ddb9b'
MEMBER_SHA256 = '2131cadc72381d802707e88d8962192479c94842840e32049e85aa46b47d241e'
MEMBER = 'linedata_poncha_springs.XYZ'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def stream_hash(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()


def verify(archive_path, report_path):
    with Path(report_path).open('rb') as stream:
        raw_report = stream.read(65537)
    require(len(raw_report) <= 65536 and hashlib.sha256(raw_report).hexdigest() == REPORT_SHA256,
            'poncha_report_identity')
    report = json.loads(raw_report)
    require(report['schema'] == 'm04-poncha-custody-1' and report['archive_sha256'] == ARCHIVE_SHA256
            and report['archive_bytes'] == 31422374 and report['member'] == MEMBER
            and report['member_crc32'] == 1328217629 and report['field_inversion_eligible'] is False
            and report['field_accepted'] is False and report['predictive_score'] is None,
            'poncha_report_contract')
    inventory = report['inventory']
    expected = {line['line_id']: line for line in inventory['lines']}
    require(len(expected) == len(inventory['lines']) == 104, 'poncha_line_inventory')
    groups = {}
    member_hash = hashlib.sha256()
    size = count = 0
    with Path(archive_path).open('rb') as archive:
        archive.seek(0, 2)
        require(archive.tell() == 31422374, 'poncha_archive_size')
        archive.seek(0)
        require(stream_hash(archive) == ARCHIVE_SHA256, 'poncha_archive_identity')
        archive.seek(0)
        with zipfile.ZipFile(archive) as zipped:
            members = zipped.infolist()
            require(len(members) == 1 and members[0].filename == MEMBER
                    and members[0].file_size == 126427693 and members[0].CRC == 1328217629
                    and not members[0].flag_bits & 1, 'poncha_member_identity')
            with zipped.open(members[0]) as stream:
                while raw := stream.readline(351):
                    size += len(raw)
                    require(size <= 126427693 and raw.endswith(b'\n'), 'poncha_record_size')
                    row = raw.removesuffix(b'\n').removesuffix(b'\r')
                    require(len(row) == 347, 'poncha_record_width')
                    member_hash.update(raw)
                    count += 1
                    line_id = str(int(row[5:13]))
                    require(line_id in expected, 'poncha_unknown_line')
                    lat, lon, height = (float(row[a:b]) for a, b in ((54, 67), (67, 80), (164, 172)))
                    require(all(map(math.isfinite, (lat, lon, height))) and -90 <= lat <= 90
                            and -180 <= lon <= 180 and height > -1000, 'poncha_geometry')
                    if line_id not in groups:
                        groups[line_id] = [0, hashlib.sha256(), [[v, v] for v in (lat, lon, height)]]
                    group = groups[line_id]
                    group[0] += 1
                    group[1].update(raw)
                    for bounds, value in zip(group[2], (lat, lon, height), strict=True):
                        bounds[0] = min(bounds[0], value)
                        bounds[1] = max(bounds[1], value)
    require(size == inventory['bytes'] == 126427693 and count == inventory['rows'] == 362257
            and member_hash.hexdigest() == inventory['sha256'] == MEMBER_SHA256
            and inventory['invalid_geometry_rows'] == inventory['unassigned_rows'] == 0
            and set(groups) == set(expected), 'poncha_member_inventory')
    reserved = sorted(groups, key=lambda line: (hashlib.sha256(
        ('poncha-custody-lines-1|104729|' + line).encode('ascii')).hexdigest(), line))[:math.ceil(len(groups)/5)]
    require(reserved == report['reserved_line_ids'], 'poncha_reserved_membership')
    for line_id, (n, digest, bounds) in groups.items():
        line = expected[line_id]
        require(line['rows'] == n and line['sha256'] == digest.hexdigest()
                and line['invalid_geometry_rows'] == 0
                and [line[key] for key in ('latitude_deg', 'longitude_deg', 'gps_height_m')] == bounds
                and line['role'] == ('reserved_not_scored' if line_id in reserved else 'development'),
                'poncha_line_mismatch')
    return dict(schema='m04-poncha-independent-custody-1', archive_sha256=ARCHIVE_SHA256,
                report_sha256=REPORT_SHA256, member_sha256=MEMBER_SHA256, rows=count,
                lines=len(groups), reserved_lines=len(reserved), field_accepted=False,
                predictive_score=None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.archive, args.report), sort_keys=True, separators=(',', ':')))
