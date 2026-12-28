"""Align delayed magnetic observations to independently supplied navigation."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys

FIELDS = ("line_id", "line_role", "sample_order", "time_s", "easting_m", "northing_m", "sensor_height_m", "value_nt")
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 25_000


def align_lag(body: bytes, lag_s: float, max_gap_s: float) -> dict:
    """A positive lag means field(t) represents position at navigation time t-lag."""
    if not isinstance(body, bytes) or not 0 < len(body) <= MAX_BYTES:
        raise ValueError("CSV must contain 1 byte to 16 MiB")
    if not math.isfinite(lag_s) or lag_s < 0 or not math.isfinite(max_gap_s) or max_gap_s <= 0:
        raise ValueError("Lag must be nonnegative and maximum navigation gap positive, in seconds")
    reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig"), newline=""), strict=True)
    if reader.fieldnames is None or len(reader.fieldnames) != len(FIELDS) or set(reader.fieldnames) != set(FIELDS):
        raise ValueError("CSV must contain exactly the declared lag columns")
    rows, lines = [], {}
    for row in reader:
        if len(rows) >= MAX_ROWS or set(row) != set(FIELDS) or any(v is None for v in row.values()):
            raise ValueError("Invalid CSV row or row limit exceeded")
        line, role = row['line_id'].strip(), row['line_role'].strip()
        if not line or role not in ('flight', 'tie'):
            raise ValueError("Invalid line identity or role")
        values = []
        for name in FIELDS[2:]:
            if not re.fullmatch(r'[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?', row[name].strip(), re.IGNORECASE):
                raise ValueError(f'Invalid {name}')
            try:
                value = float(row[name])
            except ValueError as error:
                raise ValueError(f"Invalid {name}") from error
            if not math.isfinite(value):
                raise ValueError(f"Nonfinite {name}")
            values.append(value)
        order, time, x, y, height, field = values
        key = role, line
        previous = lines.setdefault(key, [])
        if previous and (order <= previous[-1][0] or time <= previous[-1][1]):
            raise ValueError("Sample order and time must increase strictly within each line")
        previous.append((order, time, x, y, height))
        rows.append((key, len(previous) - 1, field))
    if not rows:
        raise ValueError("CSV contains no observations")
    import bisect
    times = {key: [r[1] for r in line] for key, line in lines.items()}
    aligned, excluded = [], []
    for index, (key, local, field) in enumerate(rows):
        line = lines[key]
        order, time, *_ = line[local]
        target = time - lag_s
        if not math.isfinite(target):
            raise ValueError('Nonfinite navigation time')
        right = bisect.bisect_left(times[key], target)
        if right < len(line) and line[right][1] == target:
            xyz = line[right][2:]
        elif right == 0 or right == len(line):
            excluded.append(dict(row=index, reason='outside_navigation'))
            continue
        else:
            a, b = line[right - 1], line[right]
            if b[1] - a[1] > max_gap_s:
                excluded.append(dict(row=index, reason='navigation_gap'))
                continue
            fraction = (target - a[1]) / (b[1] - a[1])
            xyz = tuple(a[j] + fraction * (b[j] - a[j]) for j in range(2, 5))
            if not all(math.isfinite(v) for v in (fraction, *xyz)):
                raise ValueError('Nonfinite interpolated navigation')
        aligned.append(dict(source_row=index, line_id=key[1], line_role=key[0], sample_order=order,
                            field_time_s=time, navigation_time_s=target, easting_m=xyz[0], northing_m=xyz[1],
                            sensor_height_m=xyz[2], value_nt=field))
    return dict(schema='magnetic-lag-alignment-1', source_sha256=hashlib.sha256(body).hexdigest(),
                lag_s=lag_s, max_gap_s=max_gap_s, rows=aligned, excluded=excluded,
                convention='field(t) assigned to navigation(t-lag); linear interpolation within each line only')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New receipt file on E:')
    parser.add_argument('--lag-s', type=float, required=True)
    parser.add_argument('--max-gap-s', type=float, required=True)
    args = parser.parse_args(argv)
    try:
        if args.input.is_symlink() or not args.input.is_file():
            raise ValueError('Input must be a regular file')
        with args.input.open('rb') as stream:
            result = align_lag(stream.read(MAX_BYTES + 1), args.lag_s, args.max_gap_s)
        encoded = json.dumps(result, allow_nan=False, separators=(',', ':')).encode()
        with args.output.open('xb') as stream:
            stream.write(encoded)
    except (OSError, ValueError, UnicodeError, csv.Error) as error:
        parser.exit(2, f'Lag alignment failed: {error}\n')
    print(json.dumps(dict(rows=len(result['rows']), excluded=len(result['excluded']), sha256=hashlib.sha256(encoded).hexdigest())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
