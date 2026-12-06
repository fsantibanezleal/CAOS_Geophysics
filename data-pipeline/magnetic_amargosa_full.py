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

import numpy as np

from magnetic_amargosa import AmargosaError as TrackSelectionError, select_tracks
from magnetic_processing import MagneticProcessingError, process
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


def process_m03(selected: list[dict], record: dict, source_sha256: str, *,
                bounds: tuple[float, float, float, float], flight_cluster_m: float = 200.0,
                tie_cluster_m: float = 500.0, orientation_limit_deg: float = 30.0,
                grid_spacing_m: float = 100.0, holdout_fraction: float = 0.2,
                seed: str = "amargosa-1999-m03-v1", acquisition_receipt: dict | None = None) -> dict:
    """Run the established M03 line/QC/interpolation method on a bounded source ROI."""
    if record.get("source_id") != SOURCE_ID or record.get("rights_decision") not in {
            "provider-link-only", "mirror", "derivative-only"}:
        raise AmargosaArchiveError("M03 requires this pinned source and an explicit local processing right")
    data = {
        "source_record_indices": [row["source_record_index"] for row in selected],
        "line_ids": [row["line_id"] for row in selected],
        "easting_m": np.asarray([row["easting_nad27_utm11_m"] for row in selected], dtype=np.float64),
        "northing_m": np.asarray([row["northing_nad27_utm11_m"] for row in selected], dtype=np.float64),
        "levelled_anomaly_nT": np.asarray([row["levelled_tmi_nT"] for row in selected], dtype=np.float64),
        "radar_height_m": np.asarray([row["radar_clearance_reported_m"] for row in selected], dtype=np.float64),
    }
    try:
        rows, selection = select_tracks(
            data, bounds=bounds, flight_cluster_m=flight_cluster_m, tie_cluster_m=tie_cluster_m,
            orientation_limit_deg=orientation_limit_deg,
        )
    except (TrackSelectionError, KeyError, TypeError, ValueError) as error:
        raise AmargosaArchiveError(f"M03 line selection failed: {error}") from error
    source_row_ids = [row.pop("source_record_index") for row in rows]
    selection["selected_source_record_indices"] = source_row_ids
    request = {
        "schema": "magnetic-flightline-process-request-1",
        "source": {
            "source_id": SOURCE_ID,
            "sha256": source_sha256,
            "citation": "USGS OFR 01-0145; Sander Geophysics Ltd. 1999 Amargosa survey.",
            "rights_decision": record["rights_decision"],
            "processing_state": "USGS contractor-corrected and levelled anomaly; provider corrections retained and not repeated",
            "value_unit": "nT",
            "value_quantity": "provider-levelled total-field anomaly",
            "sensor_height_reference": "reported radar terrain clearance; not magnetometer sensor MSL elevation",
        },
        "frame": {"crs": "NAD27 / UTM zone 11N (EPSG:26711)",
                  "coordinates_are_projected": True, "linear_unit": "m"},
        "mapping": {"easting": "E", "northing": "N", "value": "anomaly_nT", "line_id": "track_id",
                    "line_role": "role", "sensor_height_m": "radar_height_m", "sample_order": "sample_order"},
        "settings": {"grid_spacing_m": grid_spacing_m, "holdout_fraction": holdout_fraction, "seed": seed},
        "rows": rows,
    }
    try:
        result = process(request, source_hash_verified=True)
    except MagneticProcessingError as error:
        raise AmargosaArchiveError(f"M03 interpolation failed: {error}") from error
    result["source_selection"] = selection
    result["source_acquisition_receipt"] = {
        "source_id": SOURCE_ID,
        "asset_id": f"sha256:{source_sha256}",
        "bytes": record["expected_bytes"],
        "sha256": source_sha256,
        "rights_decision": record["rights_decision"],
        "local_only": record["rights_decision"] == "provider-link-only",
        "citation": record["citation"],
        "acquisition_method": acquisition_receipt.get("acquisition_method") if acquisition_receipt else "verified-source-ledger",
        "validation_status": "hash-verified",
    }
    for sample, source_record_index in zip(result["survey_samples"], source_row_ids, strict=True):
        sample["source_record_index"] = source_record_index
    return result


def _write_selection(output_dir: Path, summary: dict, selected: list[dict], root: Path,
                     m03_result: dict | None = None) -> Path:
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
        if m03_result is not None:
            encoded_result = json.dumps(m03_result, allow_nan=False, separators=(",", ":")).encode("utf-8")
            (staged / "m03-result.json").write_bytes(encoded_result)
            summary["m03_result_sha256"] = hashlib.sha256(encoded_result).hexdigest()
            summary["m03_result_summary"] = {
                "selected_rows": m03_result["source_selection"]["selected_row_count"],
                "flight_tracks": m03_result["source_selection"]["track_count"]["flight"],
                "tie_tracks": m03_result["source_selection"]["track_count"]["tie"],
                "heldout_interpolation": m03_result["heldout_interpolation"],
                "inverse_model": m03_result["claims"]["inverse_model"],
                "scientific_release_accepted": m03_result["claims"]["scientific_release_accepted"],
                "redistribution_allowed": m03_result["source_acquisition_receipt"]["rights_decision"] == "mirror",
            }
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
    parser.add_argument("--m03", action="store_true", help="run the established local M03 line/QC/interpolation workflow")
    parser.add_argument("--flight-cluster-m", type=float, default=200.0)
    parser.add_argument("--tie-cluster-m", type=float, default=500.0)
    parser.add_argument("--orientation-limit-deg", type=float, default=30.0)
    parser.add_argument("--grid-spacing-m", type=float, default=100.0)
    parser.add_argument("--holdout-fraction", type=float, default=0.2)
    parser.add_argument("--seed", default="amargosa-1999-m03-v1")
    args = parser.parse_args(argv)
    if (args.bounds is None) != (args.output_dir is None):
        parser.error("--bounds and --output-dir must be provided together")
    if args.m03 and (args.bounds is None or args.channel != "levelled_tmi_nT"):
        parser.error("--m03 requires --bounds and the provider-levelled_tmi_nT channel")
    try:
        root = local_data_root(args.data_root)
        source, acquired_path, acquisition_receipt = acquire_source(SOURCE_ID, local_file=args.input, root=root)
        source_path = acquired_path if args.input is None else Path(args.input)
        summary, selected = audit_and_select(source_path, source, bounds=tuple(args.bounds) if args.bounds else None,
                                             channel=args.channel)
        m03_result = None
        if args.m03:
            m03_result = process_m03(
                selected, source, summary["source_sha256"], bounds=tuple(args.bounds),
                flight_cluster_m=args.flight_cluster_m, tie_cluster_m=args.tie_cluster_m,
                orientation_limit_deg=args.orientation_limit_deg, grid_spacing_m=args.grid_spacing_m,
                holdout_fraction=args.holdout_fraction, seed=args.seed,
                acquisition_receipt=acquisition_receipt,
            )
        if args.output_dir:
            destination = args.output_dir
            if not destination.is_absolute():
                destination = root / destination
            print(json.dumps({**summary, "output_dir": str(_write_selection(destination, summary, selected, root,
                                                                               m03_result=m03_result))},
                             indent=2))
        else:
            print(json.dumps(summary, indent=2))
    except (AmargosaArchiveError, SourceError, OSError, ValueError) as error:
        print(f"Amargosa 1999 audit failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
