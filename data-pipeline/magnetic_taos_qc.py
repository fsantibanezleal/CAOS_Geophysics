"""Hash-pinned, local-only inventory of the USGS Taos airborne survey.

This is source ingestion and channel/geometry QC. It deliberately does not
interpret radar clearance as magnetometer height or make an inversion claim.
"""
from __future__ import annotations

import argparse
import csv
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import tempfile

from sources import SourceError, acquire_source, load_ledger, local_data_root


SOURCE_ID = "usgs-taos-airborne-lines"
SOURCE_COLUMNS = (
    "LINE", "DIR", "FLT", "X_84F", "Y_84F", "X_27F", "Y_27F", "LON_84F", "LAT_84F",
    "FIDUCIAL", "DATE", "UTC", "RALT_ML", "Z_FIN", "MAGR", "MAG_IGRF", "MAG2_GL", "DEMZ_FIN", "DIURNAL",
)
NUMERIC_COLUMNS = tuple(column for column in SOURCE_COLUMNS if column != "DATE")
CHANNEL_UNITS = {
    "LINE": "source line identifier", "DIR": "degrees", "FLT": "flight identifier",
    "X_84F": "m", "Y_84F": "m", "X_27F": "m", "Y_27F": "m",
    "LON_84F": "degrees_east", "LAT_84F": "degrees_north", "FIDUCIAL": "source counter",
    "UTC": "s", "RALT_ML": "m", "Z_FIN": "m", "MAGR": "nT", "MAG_IGRF": "nT",
    "MAG2_GL": "nT", "DEMZ_FIN": "m", "DIURNAL": "nT",
}
SECTION = re.compile(rb"^\s*(Line|Tie)\s+(\d+)\s*$", re.IGNORECASE)
DATE = re.compile(r"^\d{4}/\d{2}/\d{2}$")


class TaosError(ValueError):
    """The pinned source bytes do not satisfy the reviewed source contract."""


def _number(token: str, row_number: int, column: str) -> float:
    try:
        value = float(token)
    except (ValueError, OverflowError) as error:
        raise TaosError(f"source line {row_number}: {column} is not numeric") from error
    if not math.isfinite(value):
        raise TaosError(f"source line {row_number}: {column} is non-finite")
    return value


def parse_archive(source: Path, csv_path: Path, *, record: dict) -> dict:
    """Normalize all parseable observations; permit only the pinned truncated row."""
    source = Path(source)
    csv_path = Path(csv_path)
    if source.is_symlink() or not source.is_file():
        raise TaosError("source must be a regular, non-symlink file")
    expected_bytes = record["expected_bytes"]
    if source.stat().st_size != expected_bytes:
        raise TaosError("source byte length differs from the reviewed ledger pin")
    digest = hashlib.sha256()
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(128 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != record["sha256"]:
        raise TaosError("source SHA-256 differs from the reviewed ledger pin")

    anomaly_line = record.get("known_truncated_line")
    anomaly_id = record.get("known_truncated_line_id")
    expected_sections = record.get("expected_sections")
    if (not isinstance(anomaly_line, int) or anomaly_line < 1
            or not isinstance(anomaly_id, str) or not anomaly_id
            or record.get("known_truncated_records") != 1
            or not isinstance(expected_sections, dict)
            or set(expected_sections) != {"flight", "tie"}):
        raise TaosError("the source-specific truncation exception is missing or changed")
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    headings: dict[str, set[str]] = {"flight": set(), "tie": set()}
    counts: dict[str, int] = {"flight": 0, "tie": 0}
    line_counts: dict[str, dict[str, int]] = {"flight": {}, "tie": {}}
    ranges = {name: {"min": math.inf, "max": -math.inf} for name in NUMERIC_COLUMNS}
    malformed: list[dict] = []
    current_role: str | None = None
    current_id: str | None = None
    valid_records = 0
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=csv_path.parent,
                                         prefix=f".{csv_path.name}.", suffix=".tmp", delete=False) as output:
            temporary = Path(output.name)
            writer = csv.DictWriter(output, fieldnames=("source_line_number", "line_role", *SOURCE_COLUMNS))
            writer.writeheader()
            with source.open("rb") as raw_stream:
                for source_line, raw in enumerate(raw_stream, 1):
                    line = raw.rstrip(b"\r\n")
                    stripped = line.strip()
                    if not stripped:
                        continue
                    section = SECTION.fullmatch(stripped)
                    if section:
                        current_role = "flight" if section.group(1).lower() == b"line" else "tie"
                        current_id = section.group(2).decode("ascii")
                        if current_id in headings[current_role]:
                            raise TaosError(f"source line {source_line}: duplicate {current_role} section {current_id}")
                        headings[current_role].add(current_id)
                        continue
                    if stripped.startswith(b"/"):
                        continue

                    if source_line == anomaly_line:
                        parts = stripped.split()
                        if (b"\x00" not in raw or len(parts) != 9 or current_role != "flight"
                                or current_id != anomaly_id or parts[0].decode("ascii", "ignore") != anomaly_id):
                            raise TaosError("the pinned malformed row no longer matches its documented NUL-truncation signature")
                        malformed.append({"source_line_number": source_line, "line_id": current_id,
                                          "role": current_role, "reason": "embedded NUL bytes truncate the 19-channel row",
                                          "raw_line_bytes": len(line), "nul_bytes": raw.count(b"\x00")})
                        continue
                    if b"\x00" in raw:
                        raise TaosError(f"source line {source_line}: unexpected NUL bytes")
                    if current_role is None or current_id is None:
                        raise TaosError(f"source line {source_line}: observation appears outside a Line/Tie section")
                    try:
                        tokens = stripped.decode("ascii").split()
                    except UnicodeDecodeError as error:
                        raise TaosError(f"source line {source_line}: non-ASCII observation") from error
                    if len(tokens) != len(SOURCE_COLUMNS):
                        raise TaosError(f"source line {source_line}: expected 19 channels, received {len(tokens)}")
                    if tokens[0] != current_id:
                        raise TaosError(f"source line {source_line}: row line ID differs from its section header")
                    if not DATE.fullmatch(tokens[10]):
                        raise TaosError(f"source line {source_line}: DATE does not match YYYY/MM/DD")
                    try:
                        date.fromisoformat(tokens[10].replace("/", "-"))
                    except ValueError as error:
                        raise TaosError(f"source line {source_line}: DATE is not a calendar date") from error
                    values = {name: token for name, token in zip(SOURCE_COLUMNS, tokens)}
                    for column in NUMERIC_COLUMNS:
                        value = _number(values[column], source_line, column)
                        bounds = ranges[column]
                        bounds["min"] = min(bounds["min"], value)
                        bounds["max"] = max(bounds["max"], value)
                    writer.writerow({"source_line_number": source_line, "line_role": current_role, **values})
                    valid_records += 1
                    counts[current_role] += 1
                    line_counts[current_role][current_id] = line_counts[current_role].get(current_id, 0) + 1
        if valid_records != record["record_count"] or len(malformed) != record["known_truncated_records"]:
            raise TaosError("parsed observation or reviewed malformed-row count differs from ledger")
        if (len(headings["flight"]) != expected_sections["flight"]
                or len(headings["tie"]) != expected_sections["tie"]):
            raise TaosError("flight/tie section counts differ from reviewed archive metadata")
        if set(line_counts["flight"]) != headings["flight"] or set(line_counts["tie"]) != headings["tie"]:
            raise TaosError("at least one declared line section has no valid observations")
        temporary.replace(csv_path)
    except BaseException:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise

    csv_digest = hashlib.sha256()
    with csv_path.open("rb") as stream:
        for block in iter(lambda: stream.read(128 * 1024), b""):
            csv_digest.update(block)
    return {
        "schema": "inverse-earth.usgs-taos-local-qc/v1",
        "source_id": SOURCE_ID,
        "source_bytes": expected_bytes,
        "source_sha256": digest.hexdigest(),
        "source_url": record["object_url"],
        "citation": record["citation"],
        "rights_decision": record["rights_decision"],
        "normalized_csv": csv_path.name,
        "normalized_csv_bytes": csv_path.stat().st_size,
        "normalized_csv_sha256": csv_digest.hexdigest(),
        "normalized_records": valid_records,
        "source_sections": {"flight": len(headings["flight"]), "tie": len(headings["tie"])},
        "record_counts": counts,
        "per_line_record_counts": line_counts,
        "malformed_records_excluded": malformed,
        "channels": {name: {"unit": CHANNEL_UNITS[name], **bounds} for name, bounds in ranges.items()},
        "coordinate_reference": "WGS84 / UTM zone 13N as stated by the source; metre axes X_84F, Y_84F",
        "channel_semantics": {
            "MAGR": "despiked raw total field magnetic intensity; not raw sensor time series",
            "MAG_IGRF": "residual after source diurnal correction, lag correction and IGRF removal",
            "MAG2_GL": "provider final residual magnetic intensity; no additional correction applied here",
            "RALT_ML": "helicopter radar terrain clearance; magnetometer sensor altitude/lever arm not established",
            "Z_FIN": "GPS altitude; source describes datum/accuracy limitations",
            "DEMZ_FIN": "source field Z_FIN minus RALT_ML; not independently regenerated",
        },
        "processing": "Source-byte inventory and lossless channel normalization only; no correction, levelling, gridding or inversion.",
        "eligibility": "QC-only. Not eligible for magnetic-susceptibility inversion: exact magnetometer trajectory and sensor-to-navigation vertical lever arm are not established by reviewed metadata.",
        "limits": [
            "One source row is malformed and excluded from normalized observations; its original bytes remain in the pinned raw file and its line number is recorded.",
            "Public USGS distribution was located, but a redistribution license was not established; raw and derivative arrays remain local.",
            "Radar terrain clearance is not magnetic sensor height; no height correction or common-elevation continuation is performed.",
            "This inventory does not reproduce USGS corrections or prove geological/inversion accuracy.",
        ],
        "parser": "data-pipeline/magnetic_taos_qc.py",
        "parser_version": "taos-local-qc/v1",
    }


def run(data_root: Path, *, local_file: Path | None = None) -> dict:
    root = local_data_root(data_root)
    record = load_ledger()[SOURCE_ID]
    _, raw_path, receipt = acquire_source(SOURCE_ID, root=root, local_file=local_file)
    source_path = root / record["raw_path"]
    output_dir = root / "data/derived/usgs-taos-2004-1229"
    result = parse_archive(source_path, output_dir / "observations.csv", record=record)
    result["acquisition_receipt"] = receipt
    result["verified_raw_storage_key"] = raw_path.relative_to(root).as_posix()
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "qc-manifest.json"
    temp = manifest_path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(manifest_path)
    result["manifest_path"] = str(manifest_path)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, help="absolute local data root outside the repository")
    parser.add_argument("--file", type=Path, help="already downloaded provider file; verified against the ledger pin")
    args = parser.parse_args(argv)
    try:
        root = args.data_root or local_data_root()
        result = run(root, local_file=args.file)
    except (OSError, SourceError, TaosError, KeyError) as error:
        print(f"Taos QC failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
