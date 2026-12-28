"""Conditional repeat-contrast diagnostics for the pinned Sierra Vista release.

No anomaly, independent background or inversion weights are produced.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import sys

import pyproj
import sierra_vista_gravity_qc as source

REPO = Path(__file__).resolve().parents[1]
BLOCK_M, BUFFER_M, MAX_PAIR_M, SEED = 5000, 1000, 10000, 104729
NORMAL_ABS_MEDIAN = 0.6744897501960817


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(body):
    return hashlib.sha256(body).hexdigest()


def external(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve().is_relative_to(REPO):
        raise ValueError("Use an absolute path outside the repository")
    return path


def dbf_records(body):
    """Return raw fields so geometry planning never decodes gravity values."""
    if len(body) < 33:
        raise ValueError("Truncated DBF")
    count, header, stride = struct.unpack_from("<IHH", body, 4)
    if (count > 1000 or header < 33 or (header - 33) % 32 or header > len(body)
            or body[header - 1] != 13 or stride < 2
            or len(body) not in (header + count * stride, header + count * stride + 1)
            or (len(body) == header + count * stride + 1 and body[-1] != 26)):
        raise ValueError("Invalid DBF layout")
    fields, offset = [], 1
    for pos in range(32, header - 1, 32):
        desc = body[pos:pos + 32]
        name = desc[:11].split(b"\0", 1)[0].decode("ascii")
        width = desc[16]
        if not width or chr(desc[11]) not in ("C", "N", "F"):
            raise ValueError("Invalid DBF field")
        fields.append((name, offset, width))
        offset += width
    if tuple(f[0] for f in fields) != source.FIELDS or offset != stride:
        raise ValueError("Unexpected DBF schema")
    records = []
    for i in range(count):
        row = body[header + i * stride:header + (i + 1) * stride]
        if row[0] != 32:
            raise ValueError("Deleted DBF row")
        records.append({name: row[start:start + width] for name, start, width in fields})
    return records


def load(directory):
    directory = external(directory)
    files = {}
    for suffix, (size, digest) in source.PINS.items():
        path = directory / (source.STEM + suffix)
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
            raise ValueError(f"Invalid {suffix} source")
        body = path.read_bytes()
        if len(body) != size or sha(body) != digest:
            raise ValueError(f"Changed {suffix} source")
        files[suffix] = body
    rows, points = dbf_records(files[".dbf"]), source.read_points(files[".shp"])
    if len(rows) != len(points):
        raise ValueError("Geometry count mismatch")
    return rows, points


def number(row, field):
    try:
        value = float(row[field].decode("ascii").strip())
    except (ValueError, UnicodeError, KeyError):
        raise ValueError(f"Invalid {field}") from None
    if not math.isfinite(value):
        raise ValueError(f"Nonfinite {field}")
    return value


def plan_geometry(rows, points):
    if not rows or len(rows) != len(points) or len(rows) > 1000:
        raise ValueError("Invalid geometry count")
    project = pyproj.Transformer.from_crs(6318, 6341, always_xy=True, allow_ballpark=False)
    positions = []
    for row, (px, py) in zip(rows, points):
        station = row["Station"].decode("ascii").strip().casefold()
        lon, lat = number(row, "Long"), number(row, "Lat")
        if not station or not (-112 < lon < -108 and 30 < lat < 33):
            raise ValueError("Invalid station or coordinate")
        x, y = project.transform(lon, lat, errcheck=True)
        if not all(map(math.isfinite, (x, y, px, py))):
            raise ValueError("Nonfinite geometry")
        reason = None
        if station in source.HANDHELD or station == "ant3":
            reason = "non_survey_grade_or_prior_position"
        elif max(abs(px - lon), abs(py - lat)) > 1e-6:
            reason = "geometry_disagreement"
        positions.append((station, x, y, (math.floor(x / BLOCK_M), math.floor(y / BLOCK_M)), reason))
    counts = Counter(p[0] for p in positions)
    eligible = [i for i, p in enumerate(positions) if not p[4] and counts[p[0]] == 1]
    blocks = {positions[i][3] for i in eligible}
    if len(blocks) < 5:
        raise ValueError("Insufficient spatial blocks")
    ordered = sorted(blocks, key=lambda b: (sha(canonical([SEED, *b])), b))
    outer_blocks = set(ordered[:math.ceil(len(ordered) / 5)])
    outer = [i for i in eligible if positions[i][3] in outer_blocks]

    def distance(i, j):
        return math.hypot(positions[i][1] - positions[j][1], positions[i][2] - positions[j][2])

    development, excluded = [], {}
    for i, (station, _, _, block, reason) in enumerate(positions):
        if counts[station] != 1:
            excluded[str(i)] = "duplicate_station"
        elif reason:
            excluded[str(i)] = reason
        elif block in outer_blocks:
            continue
        elif any(distance(i, j) <= BUFFER_M for j in outer):
            excluded[str(i)] = "outer_buffer"
        else:
            development.append(i)
    # Deterministic disjoint nearest pairs, selected without gravity values.
    candidates = sorted((distance(i, j), positions[i][0], positions[j][0], i, j)
                        for k, i in enumerate(development) for j in development[k + 1:]
                        if 0 < distance(i, j) <= MAX_PAIR_M)
    used, pairs = set(), []
    for d, _, _, i, j in candidates:
        if i not in used and j not in used:
            pairs.append([i, j, d])
            used.update((i, j))
    if not outer or len(pairs) < 8:
        raise ValueError("Insufficient development pairs or outer blocks")
    plan = dict(schema="geophysics.sierra-vista-repeat-plan/v1", source_sha256=source.PINS[".dbf"][1],
                geometry_sha256=source.PINS[".shp"][1], projection="EPSG:6341", block_m=BLOCK_M,
                buffer_m=BUFFER_M, max_pair_m=MAX_PAIR_M, seed=SEED,
                pyproj=pyproj.__version__, proj=pyproj.proj_version_str,
                development_rows=development, outer_rows=outer, excluded=excluded, pairs=pairs)
    plan["plan_sha256"] = sha(canonical(plan))
    return plan


def estimate(rows, points, plan):
    expected = plan_geometry(rows, points)
    if canonical(plan) != canonical(expected):
        raise ValueError("Plan differs from geometry-only replay")
    observations = {}
    for i in expected["development_rows"]:
        row = rows[i]
        g14, g15, sd14, sd15 = (number(row, field) for field in ("g_2014", "g_2015", "sd_2014", "sd_2015"))
        if min(sd14, sd15) <= 0:
            raise ValueError("Nonpositive published marginal SD")
        observations[i] = dict(station=row["Station"].decode("ascii").strip(),
                               change_microgal=g15 - g14, sd_2014_microgal=sd14, sd_2015_microgal=sd15)
    contrasts = []
    for i, j, distance in expected["pairs"]:
        a, b = observations[i], observations[j]
        delta = a["change_microgal"] - b["change_microgal"]
        scale = math.hypot(a["sd_2014_microgal"], a["sd_2015_microgal"],
                           b["sd_2014_microgal"], b["sd_2015_microgal"])
        contrasts.append(dict(rows=[i, j], distance_m=distance, contrast_microgal=delta,
                              marginal_independence_scale_microgal=scale, standardized_contrast=delta / scale))
    apparent = statistics.median(abs(p["contrast_microgal"]) for p in contrasts) / NORMAL_ABS_MEDIAN / 2
    factor = statistics.median(abs(p["standardized_contrast"]) for p in contrasts) / NORMAL_ABS_MEDIAN
    return dict(schema="geophysics.sierra-vista-repeat-scatter/v1",
                source_doi="10.5066/F7SQ8XHX", source_sha256={k: v[1] for k, v in source.PINS.items()},
                implementation_sha256=sha(Path(__file__).read_bytes()), plan_sha256=expected["plan_sha256"],
                development_rows=len(observations),
                observations=[dict(source_row=i, **row) for i, row in observations.items()],
                pair_count=len(contrasts), contrasts=contrasts,
                conditional_equivalent_epoch_scatter_microgal=apparent,
                conditional_marginal_scale_factor=factor,
                modelling_eligible=False, outer_values_decoded=False, independent_background=False,
                limitations=["Physical gravity change may vary between paired stations.",
                             "Per-epoch equivalent scatter assumes locally equal true change, independent Gaussian errors and equal epoch variance.",
                             "Network adjustment and shared bases can correlate errors; marginal SDs do not determine covariance.",
                             "The scale factor assumes independent marginal errors and is diagnostic only.",
                             "The public source and earlier aggregate QC are not a sealed independent validation set.",
                             "No CBA, fixed background, surface or inversion weights are derived."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "report"))
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        rows, points = load(args.source_dir)
        if args.action == "plan":
            result = plan_geometry(rows, points)
        else:
            if not args.plan or args.plan.is_symlink() or args.plan.stat().st_size > 1000000:
                raise ValueError("A bounded external plan is required")
            result = estimate(rows, points, json.loads(external(args.plan).read_bytes()))
        with external(args.output).open("xb") as stream:
            stream.write(canonical(result))
        print(json.dumps({k: result[k] for k in ("schema", "plan_sha256")}))
        return 0
    except (OSError, ValueError, UnicodeError, struct.error, pyproj.exceptions.ProjError) as error:
        print(f"Repeat diagnostic failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
