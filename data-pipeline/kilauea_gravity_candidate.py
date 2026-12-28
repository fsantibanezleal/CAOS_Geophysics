"""Source-bound Kilauea candidate intake and development-only QC.

No CBA uncertainty is inferred from the instrument reading dispersion.
"""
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

SHA256 = "d3e86ee5866bc6d589778bf9b98882503f376b2ac473c94efc1240d35bba7df1"
SIZE = 57870
HEADER = ("Station,Date,UTC,Latitude,Longitude,Easting,Northing,EllipsoidalHeight,"
          "EllipsoidalHeightErr,OrthometricElevation,OrthometricElevationErr,MeterGrav,"
          "StdDev,MDDriftCorr,DDriftCorr,LatCorr,FACorr,TerrCorr,CBAGrav").split(",")
BLOCK = 500.0
BUFFER = 100.0
REPO = Path(__file__).resolve().parents[1]


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def number(row, key):
    try:
        value = float(row[key])
    except (KeyError, ValueError, TypeError):
        raise ValueError(f"Invalid {key}") from None
    if not math.isfinite(value):
        raise ValueError(f"Nonfinite {key}")
    return value


def read_source(path):
    if path.resolve().is_relative_to(REPO):
        raise ValueError("Source must be outside the repository")
    if path.is_symlink() or not path.is_file() or path.stat().st_size != SIZE:
        raise ValueError("Source must be a regular file of the pinned size")
    body = path.read_bytes()
    if len(body) != SIZE or hashlib.sha256(body).hexdigest() != SHA256:
        raise ValueError("Source SHA-256 mismatch")
    reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig"), newline=""), strict=True)
    if reader.fieldnames != HEADER:
        raise ValueError("Unexpected CSV header")
    rows = list(reader)
    if len(rows) != 306 or any(None in r or any(v is None for v in r.values()) for r in rows):
        raise ValueError("Unexpected row count or shape")
    return rows


def geometry(rows):
    """Read only station and horizontal coordinates for split construction."""
    if not 1 <= len(rows) <= 2048:
        raise ValueError("Geometry row limit")
    ids, xy = [], []
    for row in rows:
        station = row["Station"]
        if not re.fullmatch(r"[A-Za-z0-9_]{1,32}", station):
            raise ValueError("Invalid station identifier")
        x, y = number(row, "Easting"), number(row, "Northing")
        if not 100000 <= x <= 900000 or not 0 <= y <= 10000000:
            raise ValueError("Invalid UTM coordinate")
        ids.append("s" + station)
        xy.append((x, y))
    if len(set(ids)) != len(ids) or len(set(xy)) != len(xy):
        raise ValueError("Duplicate station or coordinate")
    return ids, xy


def split_geometry(rows):
    """Geometry-only preliminary split matching the M02 block/hash policy."""
    ids, xy = geometry(rows)
    blocks = [(math.floor(x / BLOCK), math.floor(y / BLOCK)) for x, y in xy]
    # The first CSV data row was inspected during source identification.
    # Exclude its entire block from all fitting and scoring.
    preexposed = [i for i, block in enumerate(blocks) if block == blocks[0]]
    # Explicitly named base records are not independent survey targets.
    bases = [i for i, station in enumerate(ids) if station.endswith("_BASE")]
    excluded_set = set(preexposed) | set(bases)
    units = {}
    for i, block in enumerate(blocks):
        if i not in excluded_set:
            units.setdefault(block, []).append(i)
    ordered = []
    for indices in units.values():
        names = sorted(ids[i] for i in indices)
        ordered.append((digest({"seed": 104729, "station_ids": names}), names, indices))
    ordered.sort(key=lambda v: (v[0], v[1]))
    if len(ordered) < 12:
        raise ValueError("Insufficient spatial blocks")
    cut = math.ceil(len(ordered) / 5)
    outer = sorted(i for _, _, indices in ordered[:cut] for i in indices)
    if len(outer) < 10:
        raise ValueError("Insufficient outer rows")

    def near(i, targets):
        return any((xy[i][0] - xy[j][0]) ** 2 + (xy[i][1] - xy[j][1]) ** 2 <= BUFFER ** 2
                   for j in targets)

    remaining = [indices for _, _, indices in ordered[cut:]]
    embargo = sorted(i for unit in remaining for i in unit if near(i, outer))
    embargo_set = set(embargo)
    surviving = [[i for i in unit if i not in embargo_set] for unit in remaining]
    development = sorted(i for unit in surviving for i in unit)
    if len(development) < 50 or sum(bool(unit) for unit in surviving) < 6:
        raise ValueError("Insufficient development coverage")
    folds = []
    for fold in range(3):
        validation = sorted(i for unit in surviving[fold::3] for i in unit)
        vset = set(validation)
        possible = [i for i in development if i not in vset]
        buffer = [i for i in possible if near(i, validation)]
        bset = set(buffer)
        fit = [i for i in possible if i not in bset]
        if len(validation) < 10 or len(fit) < 40:
            raise ValueError("Insufficient buffered fold")
        for indices in (development, fit):
            x0, y0 = xy[indices[0]]
            vectors = [(xy[i][0] - x0, xy[i][1] - y0) for i in indices]
            if not any(abs(ax * by - ay * bx) > 1e-6 for ax, ay in vectors for bx, by in vectors):
                raise ValueError("Collinear geometry")
        folds.append({"fit_rows": fit, "validation_rows": validation, "buffer_rows": buffer})
    result = {"schema": "geophysics.kilauea-candidate-split/v1", "source_sha256": SHA256,
              "policy": "blocked-hash-3fold-sealed-1", "seed": 104729,
              "block_origin_m": [0, 0], "block_size_m": [500, 500], "buffer_m": 100,
              "preexposed_block_rows": preexposed, "base_rows": bases, "development_rows": development,
              "outer_rows": outer, "embargo_rows": embargo, "folds": folds}
    return {**result, "plan_sha256": digest(result)}


def development_qc(rows, plan):
    """Never parse observations from outer, embargo or preexposed rows."""
    if canonical(plan) != canonical(split_geometry(rows)):
        raise ValueError("Plan does not match geometry-only replay")
    indices = plan["development_rows"]
    max_error = 0.0
    discrepancy_count = 0
    sd, height_error = [], []
    for i in indices:
        row = rows[i]
        values = {k: number(row, k) for k in
                  ("MeterGrav", "StdDev", "MDDriftCorr", "DDriftCorr", "LatCorr",
                   "FACorr", "TerrCorr", "CBAGrav", "EllipsoidalHeight",
                   "EllipsoidalHeightErr", "OrthometricElevation", "OrthometricElevationErr")}
        if min(values[k] for k in ("StdDev", "EllipsoidalHeightErr", "OrthometricElevationErr")) <= 0:
            raise ValueError("Nonpositive reported dispersion or height error")
        expected = (values["MeterGrav"] + values["MDDriftCorr"] - values["DDriftCorr"]
                    - values["LatCorr"] + values["FACorr"] - values["TerrCorr"])
        error = abs(expected - values["CBAGrav"])
        max_error = max(max_error, error)
        discrepancy_count += error > 0.00001
        sd.append(values["StdDev"])
        height_error.append(values["OrthometricElevationErr"])
    return {"schema": "geophysics.kilauea-candidate-qc/v1", "source_sha256": SHA256,
            "plan_sha256": plan["plan_sha256"], "development_rows": len(indices),
            "max_cba_formula_discrepancy_mgal": max_error,
            "formula_diagnostic_tolerance_mgal": 0.00001,
            "formula_discrepancies_above_tolerance": discrepancy_count,
            "relative_gravity_stddev_range_mgal": [min(sd), max(sd)],
            "orthometric_height_error_range_m": [min(height_error), max(height_error)],
            "outer_values_read_for_qc": False, "modelling_eligible": False,
            "limitations": ["StdDev describes relative gravity, not propagated CBA uncertainty",
                            "Shared drift and terrain corrections may correlate errors",
                            "No reviewed CBA covariance, fixed background or complete M02 surface contract",
                            "Spatial split does not establish independent measurement errors"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "qc"))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True, help="External plan receipt")
    args = parser.parse_args()
    try:
        if args.plan.resolve().is_relative_to(REPO):
            raise ValueError("Plan receipt must be outside the repository")
        rows = read_source(args.source)
        plan = split_geometry(rows)
        if args.action == "plan":
            with args.plan.open("xb") as stream:
                stream.write(canonical(plan))
            print(json.dumps({"plan_sha256": plan["plan_sha256"], "outer_rows": len(plan["outer_rows"]),
                              "development_rows": len(plan["development_rows"])}))
        else:
            if args.plan.stat().st_size > 1_000_000 or args.plan.read_bytes() != canonical(plan):
                raise ValueError("Plan receipt differs from geometry-only replay")
            print(json.dumps(development_qc(rows, plan), indent=2, allow_nan=False))
    except (OSError, ValueError, UnicodeError, csv.Error) as error:
        print(f"Kilauea candidate failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
