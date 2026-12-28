"""Inspect pinned USGS Sierra Vista network-adjusted gravity for M02 eligibility.

This is a local candidate adapter, not an anomaly producer or admission gate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

STEM = "Gravity_change_in_the_Upper_San_Pedro_Basin_2014-2015"
PINS = {
    ".dbf": (28464, "dcef16d72adc634b5f077b0c5c2fbec026f984c65aa8706b5dd3f9fa234ae371"),
    ".shp": (1724, "8b1307a0e4ba186189ad8bd907274519af9af9762ae4ccb68d95ebc5675a87f1"),
    ".prj": (155, "0e36588440753f24a2599ba58555ad94c942d2bbae422bca3f8885451bf5bc30"),
}
FIELDS = ("Station", "Lat", "Long", "g_2014", "sd_2014", "g_2015", "sd_2015",
          "dg_uGal", "dg_sd_uGal", "dg_mH2O", "dg_sd_mH2O", "Height", "Height_Er")
HANDHELD = {"bv301", "chief", "ihop", "aapalo", "mw3", "mw4", "mw5", "mw6", "tw9"}


def read_dbf(body):
    if len(body) < 33:
        raise ValueError("Truncated DBF")
    count, header, stride = struct.unpack_from("<IHH", body, 4)
    if (count > 1000 or header < 33 or (header - 33) % 32 or header > len(body)
            or body[header - 1] != 13 or stride < 2
            or len(body) not in (header + count * stride, header + count * stride + 1)):
        raise ValueError("Invalid DBF layout")
    if len(body) == header + count * stride + 1 and body[-1] != 26:
        raise ValueError("Invalid DBF terminator")
    fields = []
    for offset in range(32, header - 1, 32):
        descriptor = body[offset:offset + 32]
        name = descriptor[:11].split(b"\0", 1)[0].decode("ascii")
        kind, width = chr(descriptor[11]), descriptor[16]
        if width < 1 or kind not in ("C", "F", "N"):
            raise ValueError("Unsupported DBF field")
        fields.append((name, kind, width))
    if tuple(f[0] for f in fields) != FIELDS or 1 + sum(f[2] for f in fields) != stride:
        raise ValueError("Unexpected DBF schema")
    if fields[0][1] != "C" or any(f[1] not in ("F", "N") for f in fields[1:]):
        raise ValueError("Unexpected DBF field types")
    rows = []
    for index in range(count):
        record = body[header + index * stride:header + (index + 1) * stride]
        if record[0] != 32:
            raise ValueError("Deleted or invalid DBF row")
        pos, row = 1, {}
        for name, kind, width in fields:
            token = record[pos:pos + width].decode("ascii").strip()
            pos += width
            if not token:
                raise ValueError(f"Missing {name} at row {index + 1}")
            value = token if kind == "C" else float(token)
            if kind != "C" and not math.isfinite(value):
                raise ValueError(f"Nonfinite {name} at row {index + 1}")
            row[name] = value
        rows.append(row)
    return rows


def read_points(body):
    if (len(body) < 100 or struct.unpack_from(">i", body, 0)[0] != 9994
            or struct.unpack_from(">i", body, 24)[0] * 2 != len(body)
            or struct.unpack_from("<ii", body, 28) != (1000, 1)):
        raise ValueError("Invalid point shapefile header")
    points, offset = [], 100
    while offset < len(body):
        if offset + 28 > len(body):
            raise ValueError("Truncated point record")
        number, words = struct.unpack_from(">ii", body, offset)
        shape, x, y = struct.unpack_from("<idd", body, offset + 8)
        if (number != len(points) + 1 or words != 10 or shape != 1
                or not all(map(math.isfinite, (x, y))) or len(points) >= 1000):
            raise ValueError("Invalid point record")
        points.append((x, y))
        offset += 28
    return points


def quality(rows, points):
    if not rows or len(rows) != len(points):
        raise ValueError("Point/attribute count mismatch")
    ids = [r["Station"].casefold() for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate station identifiers")
    if any(not -180 <= r["Long"] <= 180 or not -90 <= r["Lat"] <= 90 for r in rows):
        raise ValueError("Invalid geographic coordinates")
    if any(r[k] <= 0 for r in rows for k in ("sd_2014", "sd_2015", "dg_sd_uGal", "Height_Er")):
        raise ValueError("Nonpositive declared standard deviation or height error")
    delta_error = max(abs(r["g_2015"] - r["g_2014"] - r["dg_uGal"]) for r in rows)
    sd_error = max(abs(math.hypot(r["sd_2014"], r["sd_2015"]) - r["dg_sd_uGal"]) for r in rows)
    # Published values are rounded to 0.1 microGal.
    if delta_error > 0.110001 or sd_error > 0.110001:
        raise ValueError("Gravity change or quadrature SD inconsistent with published precision")
    differences = [max(abs(x - r["Long"]), abs(y - r["Lat"])) for r, (x, y) in zip(rows, points)]
    return {
        "rows": len(rows), "unique_station_ids": len(set(ids)),
        "ranges": {k: [min(r[k] for r in rows), max(r[k] for r in rows)] for k in FIELDS[1:]},
        "max_change_arithmetic_error_microgal": delta_error,
        "max_change_sd_quadrature_error_microgal": sd_error,
        "max_geometry_attribute_difference_degrees": max(differences),
        "geometry_attribute_differences_over_1e_6_degrees": sum(d > 1e-6 for d in differences),
        "handheld_2015_gps_stations": [r["Station"] for r in rows if r["Station"].casefold() in HANDHELD],
        "prior_survey_gps_stations": [r["Station"] for r in rows if r["Station"].casefold() == "ant3"],
    }


def load_candidate(directory):
    """Return verified original attributes and geometry separately, without normalization."""
    files = {}
    for suffix, (size, digest) in PINS.items():
        path = directory / (STEM + suffix)
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
            raise ValueError(f"Missing or changed {suffix} size")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Changed {suffix} SHA-256")
        files[suffix] = data
    rows = read_dbf(files[".dbf"])
    points = read_points(files[".shp"])
    return rows, points


def inspect(directory):
    rows, points = load_candidate(directory)
    return {
        "schema": "geophysics.sierra-vista-candidate-qc/v1",
        "doi": "10.5066/F7SQ8XHX", "source_sha256": {k: v[1] for k, v in PINS.items()},
        "qc": quality(rows, points),
        "modelling_eligible": False,
        "blockers": [
            "Network-adjusted absolute gravity is not a processed gravity anomaly",
            "No reviewed normal-gravity, height and terrain correction derivative or fixed background",
            "Network adjustment induces possible correlations; marginal SDs do not establish independent errors",
            "Station heights do not establish a continuous topographic surface or receiver-to-surface offsets",
            "Some positions use handheld or earlier GPS; geometry quality requires station-level review",
            "Independent spatial holdout and alternative-model evidence has not been produced",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True, help="Directory of verified USGS files")
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.source_dir), indent=2, allow_nan=False))
    except (OSError, ValueError, UnicodeError, struct.error) as error:
        print(f"Sierra Vista QC failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
