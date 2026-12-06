"""Audit and extract bounded rows from the full USGS Amargosa 1999 archive.

The fixed-width source is already corrected and levelled by its provider. This
reader preserves channel names and source row IDs; it never reapplies those
corrections or treats GPS altitude as the magnetometer's sensor elevation.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import tempfile

from sources import SourceError, acquire_source, local_data_root


SOURCE_ID = "usgs-amargosa-full-1999-local"
FIXED_WIDTH = 150
MAX_SELECTED_ROWS = 250_000
CHANNELS = {
    "uncorrected_tmi_nT": (110, 119),
    "diurnally_corrected_tmi_nT": (119, 128),
    "igrf_removed_tmi_nT": (128, 137),
    "levelled_tmi_nT": (137, 146),
}
FIELDS = {
    "line_id": (0, 8),
    "longitude_nad27_deg": (8, 20),
    "latitude_nad27_deg": (20, 30),
    "easting_nad27_utm11_m": (30, 39),
    "northing_nad27_utm11_m": (39, 49),
    "fiducial_s": (49, 58),
    "year_julian_day": (58, 64),
    "utc_hhmmss": (64, 71),
    "radar_clearance_reported_m": (71, 78),
    "barometric_height_reported_m": (78, 85),
    "gps_elevation_msl_reported_m": (85, 92),
    "ground_magnetic_igrf_corrected_nT": (92, 101),
    "remote_magnetic_igrf_corrected_nT": (101, 110),
    **CHANNELS,
}
REMOTE_FIELD = "remote_magnetic_igrf_corrected_nT"
REMOTE_MISSING_FLAG = "remote_magnetic_igrf_corrected_missing"
CSV_FIELDS = ("source_record_index", *FIELDS.keys(), REMOTE_MISSING_FLAG)


class AmargosaArchiveError(ValueError):
    """The source archive or requested selection violates its reviewed contract."""


def _digest(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(128 * 1024):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def _number(line: bytes, field: str, row_number: int) -> float:
    try:
        value = float(line.decode("ascii").strip())
    except (UnicodeDecodeError, ValueError) as error:
        raise AmargosaArchiveError(f"record {row_number}: {field} is not an ASCII number") from error
    if not math.isfinite(value):
        raise AmargosaArchiveError(f"record {row_number}: {field} must be finite")
    return value


def _parse_row(line: bytes, row_number: int) -> dict:
    if len(line) != FIXED_WIDTH:
        raise AmargosaArchiveError(
            f"record {row_number}: expected {FIXED_WIDTH} bytes, received {len(line)}"
        )
    try:
        line.decode("ascii")
    except UnicodeDecodeError as error:
        raise AmargosaArchiveError(f"record {row_number}: fixed-width record is not ASCII") from error
    if line[146:150] != b"    ":
        raise AmargosaArchiveError(f"record {row_number}: reserved columns 147-150 must be blank")

    try:
        line_id = line[0:8].decode("ascii").strip()
        day_token = line[58:64].decode("ascii").strip()
        time_token = line[64:71].decode("ascii").strip()
    except UnicodeDecodeError as error:
        raise AmargosaArchiveError(f"record {row_number}: text field is not ASCII") from error
    if not line_id:
        raise AmargosaArchiveError(f"record {row_number}: source line ID is empty")
    if (not re.fullmatch(r"\d{5}", day_token) or day_token[:2] != "99"
            or not 1 <= int(day_token[2:]) <= 366):
        raise AmargosaArchiveError(f"record {row_number}: expected a valid 1999 YYDDD date")
    if not re.fullmatch(r"\d{6}", time_token):
        raise AmargosaArchiveError(f"record {row_number}: UTC HHMMSS time is invalid")
    hours, minutes, seconds = int(time_token[:2]), int(time_token[2:4]), int(time_token[4:])
    if hours > 23 or minutes > 59 or seconds > 59:
        raise AmargosaArchiveError(f"record {row_number}: UTC HHMMSS time is outside the clock")

    record = {}
    for name, (start, end) in FIELDS.items():
        if name in {"line_id", "year_julian_day", "utc_hhmmss"}:
            continue
        raw_value = line[start:end]
        if name == REMOTE_FIELD and raw_value == b"        *":
            record[name] = None
            record[REMOTE_MISSING_FLAG] = True
        else:
            record[name] = _number(raw_value, name, row_number)
    record.setdefault(REMOTE_MISSING_FLAG, False)
    record.update(line_id=line_id, year_julian_day=day_token, utc_hhmmss=time_token)
    return record


def audit_and_select(path: Path, record: dict, *, bounds: tuple[float, float, float, float] | None = None,
                     channel: str = "levelled_tmi_nT") -> tuple[dict, list[dict]]:
    """Verify every source record and optionally retain a bounded half-open UTM window."""
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise AmargosaArchiveError("input must be a regular, non-symlink source archive")
    if record.get("source_id") != SOURCE_ID or record.get("format") != "usgs-amargosa-150byte-gz":
        raise AmargosaArchiveError("source record is not the reviewed USGS Amargosa 1999 archive")
    size, digest = _digest(path)
    if size != record["expected_bytes"] or digest != record["sha256"]:
        raise AmargosaArchiveError("compressed byte count or SHA-256 differs from the source ledger")
    if channel not in CHANNELS:
        raise AmargosaArchiveError(f"channel must be one of {', '.join(CHANNELS)}")
    if bounds is not None:
        if len(bounds) != 4 or not all(math.isfinite(float(value)) for value in bounds):
            raise AmargosaArchiveError("bounds must contain four finite UTM coordinates")
        xmin, xmax, ymin, ymax = map(float, bounds)
        if not xmin < xmax or not ymin < ymax:
            raise AmargosaArchiveError("UTM bounds must have positive width and height")
        bounds = xmin, xmax, ymin, ymax

    expanded_bytes = 0
    row_number = 0
    selected: list[dict] = []
    line_ids: set[str] = set()
    ranges = {name: [math.inf, -math.inf] for name in CHANNELS}
    coordinate_bounds = [math.inf, -math.inf, math.inf, -math.inf]
    try:
        with gzip.open(path, "rb") as stream:
            for row_number, raw in enumerate(stream, start=1):
                expanded_bytes += len(raw)
                if expanded_bytes > record["expanded_bytes"]:
                    raise AmargosaArchiveError("expanded source exceeds the pinned byte count")
                line = raw.rstrip(b"\r\n")
                parsed = _parse_row(line, row_number)
                easting = parsed["easting_nad27_utm11_m"]
                northing = parsed["northing_nad27_utm11_m"]
                if not (100_000 <= easting <= 900_000 and 3_000_000 <= northing <= 5_000_000):
                    raise AmargosaArchiveError(f"record {row_number}: reported UTM coordinates are out of zone bounds")
                coordinate_bounds[0] = min(coordinate_bounds[0], easting)
                coordinate_bounds[1] = max(coordinate_bounds[1], easting)
                coordinate_bounds[2] = min(coordinate_bounds[2], northing)
                coordinate_bounds[3] = max(coordinate_bounds[3], northing)
                line_ids.add(parsed["line_id"])
                for name in CHANNELS:
                    value = parsed[name]
                    ranges[name][0] = min(ranges[name][0], value)
                    ranges[name][1] = max(ranges[name][1], value)
                if bounds is not None:
                    xmin, xmax, ymin, ymax = bounds
                    if xmin <= easting < xmax and ymin <= northing < ymax:
                        if len(selected) >= MAX_SELECTED_ROWS:
                            raise AmargosaArchiveError(
                                f"selection exceeds the {MAX_SELECTED_ROWS}-record output limit"
                            )
                        selected.append({"source_record_index": row_number, **parsed})
    except (OSError, EOFError) as error:
        raise AmargosaArchiveError(f"source gzip stream is invalid: {error}") from error

    if row_number <= 0 or row_number != record["record_count"] or expanded_bytes != record["expanded_bytes"]:
        raise AmargosaArchiveError("expanded byte count or source row count differs from the source ledger")
    summary = {
        "schema": "geophysics.usgs-amargosa-full-audit.v1",
        "source_id": SOURCE_ID,
        "rights_decision": record["rights_decision"],
        "redistribution_allowed": record["rights_decision"] == "mirror",
        "source_sha256": digest,
        "compressed_bytes": size,
        "expanded_bytes": expanded_bytes,
        "record_count": row_number,
        "distinct_source_line_ids": len(line_ids),
        "reported_utm11_bounds_m": coordinate_bounds,
        "channel_ranges_nT": ranges,
        "selected_channel": channel,
        "selection_bounds_half_open_m": list(bounds) if bounds is not None else None,
        "selected_record_count": len(selected),
        "sensor_elevation_msl": None,
        "sensor_elevation_reason": (
            "Source reports GPS elevation and radar clearance but the reviewed specification does not establish "
            "the GPS-antenna-to-magnetometer lever arm."
        ),
        "correction_status": "provider-corrected; do not repeat diurnal, IGRF or levelling operations",
        "m04_inversion_eligible": False,
    }
    return summary, selected


def _write_selection(output_dir: Path, summary: dict, selected: list[dict], root: Path) -> Path:
    output_dir = Path(output_dir)
    root = root.resolve()
    if output_dir.exists() or output_dir.is_symlink():
        raise AmargosaArchiveError("output directory already exists; choose a new write-once destination")
    resolved_parent = output_dir.parent.resolve()
    if not resolved_parent.is_relative_to(root):
        raise AmargosaArchiveError("output directory must be under the configured external data root")
    resolved_parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".amargosa1999-", dir=resolved_parent) as temporary:
        staged = Path(temporary)
        csv_path = staged / "selected.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, extrasaction="raise")
            writer.writeheader()
            writer.writerows(selected)
        summary = {**summary, "selected_csv_sha256": _digest(csv_path)[1]}
        (staged / "audit.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        output_dir.parent.mkdir(parents=True, exist_ok=True)
        staged.rename(output_dir)
    return output_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="verified local raw archive; otherwise use the ledger object")
    parser.add_argument("--data-root", type=Path, help="external working-data root")
    parser.add_argument("--bounds", type=float, nargs=4, metavar=("XMIN", "XMAX", "YMIN", "YMAX"),
                        help="optional half-open NAD27 / UTM 11N selection in metres")
    parser.add_argument("--channel", choices=CHANNELS, default="levelled_tmi_nT")
    parser.add_argument("--output-dir", type=Path, help="new output directory under the external data root")
    args = parser.parse_args(argv)
    if (args.bounds is None) != (args.output_dir is None):
        parser.error("--bounds and --output-dir must be provided together")
    try:
        root = local_data_root(args.data_root)
        source, acquired_path, _ = acquire_source(SOURCE_ID, local_file=args.input, root=root)
        source_path = acquired_path if args.input is None else Path(args.input)
        summary, selected = audit_and_select(source_path, source, bounds=tuple(args.bounds) if args.bounds else None,
                                             channel=args.channel)
        if args.output_dir:
            destination = args.output_dir
            if not destination.is_absolute():
                destination = root / destination
            print(json.dumps({**summary, "output_dir": str(_write_selection(destination, summary, selected, root))},
                             indent=2))
        else:
            print(json.dumps(summary, indent=2))
    except (AmargosaArchiveError, SourceError, OSError, ValueError) as error:
        print(f"Amargosa 1999 audit failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
