"""Pinned USGS Frenchman Flat ground-magnetic inventory and source QC.

This preserves the provider's profile observations and field channels. It is
not a correction, source-location inversion, or susceptibility inversion.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import tempfile

from sources import SourceError, acquire_source, load_ledger, local_data_root


SOURCE_ID = "usgs-frenchman-flat-ground-magnetic"
FIELDS = (
    "x_NCS27CZ_USft", "y_NCS27CZ_USft", "NGVD29_USft", "SensorElev29_ft",
    "Diurnal_nT", "Mag_nT", "BaseMag_nT", "Dist", "Dist1", "Operator",
    "SensorHt_m", "TopConsoleHt_m", "AcqDir", "Time_UTC", "x_UTMmNAD27",
    "y_UTMmNAD27", "NAVD88_USft", "DATE", "Notes",
)
NUMERIC = (0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 14, 15, 16)
DATE_HEADER = re.compile(r"^//Date\s+(\d{4}/\d{2}/\d{2})$")
LINE_HEADER = re.compile(r"^Line\s+([A-Za-z]{1,4})$")
DATE_ROW = re.compile(r"^\d{2}/\d{2}/\d{2}$")
TIME_ROW = re.compile(r"^\d{2}:\d{2}:\d{2}(?:\.\d+)?$")
US_SURVEY_FOOT_M = 1200.0 / 3937.0


class FrenchmanError(ValueError):
    """The provider bytes do not match the exact reviewed source contract."""


def _finite(token: str, field: str, source_line: int) -> float:
    try:
        value = float(token)
    except (ValueError, OverflowError) as error:
        raise FrenchmanError(f"source line {source_line}: {field} is not numeric") from error
    if not math.isfinite(value):
        raise FrenchmanError(f"source line {source_line}: {field} is non-finite")
    return value


def parse_archive(source: Path, output_csv: Path, *, record: dict) -> dict:
    """Validate pinned source framing and write every provider observation."""
    source = Path(source)
    output_csv = Path(output_csv)
    if source.is_symlink() or not source.is_file():
        raise FrenchmanError("source must be a regular non-symlink file")
    if source.stat().st_size != record["expected_bytes"]:
        raise FrenchmanError("source length differs from the ledger pin")
    digest = hashlib.sha256()
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(128 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != record["sha256"]:
        raise FrenchmanError("source SHA-256 differs from the ledger pin")

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    sections: list[str] = []
    section_counts: dict[str, int] = {}
    row_counts: dict[str, int] = {}
    date_sections: list[str] = []
    date_counts: dict[str, int] = {}
    date_section_counts: dict[str, int] = {}
    date_mismatches: list[dict] = []
    date_mismatch_count = 0
    bounds = {FIELDS[index]: {"min": math.inf, "max": -math.inf} for index in NUMERIC}
    missing_channels = {"Diurnal_nT": 0, "Mag_nT": 0}
    zero_total_field_count = 0
    height_difference_min = math.inf
    height_difference_max = -math.inf
    current_line: str | None = None
    current_date: str | None = None
    last_time_by_line: dict[str, str] = {}
    valid_rows = 0
    flight_headers = 0

    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=output_csv.parent,
                                         prefix=f".{output_csv.name}.", suffix=".tmp", delete=False) as out:
            temporary = Path(out.name)
            writer = csv.DictWriter(out, fieldnames=("source_line_number", "survey_line_id",
                                                     "source_date_section", *FIELDS,
                                                     "Diurnal_nT_qc", "Mag_nT_qc"))
            writer.writeheader()
            with source.open("rb") as stream:
                for source_line, raw in enumerate(stream, 1):
                    if b"\x00" in raw:
                        raise FrenchmanError(f"source line {source_line}: unexpected NUL byte")
                    try:
                        text = raw.decode("ascii").strip()
                    except UnicodeDecodeError as error:
                        raise FrenchmanError(f"source line {source_line}: non-ASCII source bytes") from error
                    if not text:
                        continue
                    date_header = DATE_HEADER.fullmatch(text)
                    if date_header:
                        current_date = date_header.group(1)
                        try:
                            datetime.strptime(current_date, "%Y/%m/%d")
                        except ValueError as error:
                            raise FrenchmanError(f"source line {source_line}: invalid date section") from error
                        date_sections.append(current_date)
                        date_counts.setdefault(current_date, 0)
                        continue
                    if text.startswith("//Flight "):
                        flight_headers += 1
                        continue
                    line_header = LINE_HEADER.fullmatch(text)
                    if line_header:
                        current_line = line_header.group(1).upper()
                        if current_line in section_counts:
                            raise FrenchmanError(f"source line {source_line}: duplicate line section {current_line}")
                        sections.append(current_line)
                        section_counts[current_line] = 0
                        continue
                    if text.startswith("/"):
                        continue
                    if current_line is None or current_date is None:
                        raise FrenchmanError(f"source line {source_line}: measurement outside dated line section")

                    tokens = text.split()
                    if len(tokens) not in (19, 20):
                        raise FrenchmanError(f"source line {source_line}: expected 19 or 20 tokens, received {len(tokens)}")
                    if not DATE_ROW.fullmatch(tokens[17]):
                        raise FrenchmanError(f"source line {source_line}: DATE token is malformed")
                    try:
                        row_date = datetime.strptime(tokens[17], "%m/%d/%y").strftime("%Y/%m/%d")
                        datetime.strptime(tokens[13], "%H:%M:%S.%f" if "." in tokens[13] else "%H:%M:%S")
                    except ValueError as error:
                        raise FrenchmanError(f"source line {source_line}: invalid source date or UTC time") from error
                    if row_date != current_date:
                        date_mismatch_count += 1
                        if len(date_mismatches) < 25:
                            date_mismatches.append({"source_line_number": source_line,
                                                    "line_id": current_line,
                                                    "date_section": current_date,
                                                    "row_date": row_date})
                    if len(tokens[18:]) > 2:
                        raise FrenchmanError(f"source line {source_line}: unexpected notes payload width")

                    for index in NUMERIC:
                        if tokens[index] == "*" and index in (4, 5):
                            missing_channels[FIELDS[index]] += 1
                            continue
                        value = _finite(tokens[index], FIELDS[index], source_line)
                        if index == 5 and value == 0.0:
                            zero_total_field_count += 1
                            continue
                        item = bounds[FIELDS[index]]
                        item["min"] = min(item["min"], value)
                        item["max"] = max(item["max"], value)
                    if tokens[9] == "" or tokens[12] == "":
                        raise FrenchmanError(f"source line {source_line}: operator or acquisition direction is empty")
                    sensor_height = float(tokens[10])
                    if not 0.1 <= sensor_height <= 20.0:
                        raise FrenchmanError(f"source line {source_line}: sensor height outside 0.1..20 m")
                    previous_time = last_time_by_line.get(current_line)
                    if previous_time is not None and tokens[13] < previous_time:
                        # The source distance may start over at a new date; ordering is retained and not corrected.
                        pass
                    last_time_by_line[current_line] = tokens[13]

                    fields = {name: tokens[i] for i, name in enumerate(FIELDS[:18])}
                    fields["Notes"] = " ".join(tokens[18:])
                    diurnal_qc = "missing_provider_marker" if tokens[4] == "*" else "present"
                    mag_qc = ("missing_provider_marker" if tokens[5] == "*"
                              else "implausible_zero_total_field_retained" if float(tokens[5]) == 0.0
                              else "present")
                    writer.writerow({"source_line_number": source_line, "survey_line_id": current_line,
                                     "source_date_section": current_date, **fields,
                                     "Diurnal_nT_qc": diurnal_qc, "Mag_nT_qc": mag_qc})
                    section_counts[current_line] += 1
                    date_section_counts[current_date] = date_section_counts.get(current_date, 0) + 1
                    date_counts[row_date] = date_counts.get(row_date, 0) + 1
                    row_counts[current_line] = row_counts.get(current_line, 0) + 1
                    valid_rows += 1
                    delta_m = ((float(tokens[3]) - float(tokens[2])) * US_SURVEY_FOOT_M
                               - float(tokens[10]))
                    height_difference_min = min(height_difference_min, delta_m)
                    height_difference_max = max(height_difference_max, delta_m)

        if valid_rows != record["record_count"]:
            raise FrenchmanError(f"parsed {valid_rows} observations; ledger expects {record['record_count']}")
        if len(sections) != record["expected_line_sections"] or len(date_sections) != record["expected_date_sections"]:
            raise FrenchmanError("line/date section count differs from the reviewed source inventory")
        if len(set(sections)) != len(sections) or not valid_rows:
            raise FrenchmanError("line identities are duplicate or no valid observations were parsed")
        if (sum(section_counts.values()) != valid_rows or sum(date_section_counts.values()) != valid_rows
                or sum(date_counts.values()) != valid_rows):
            raise FrenchmanError("line/date row accounting is incomplete")
        temporary.replace(output_csv)
    except BaseException:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise

    normalized_hash = hashlib.sha256()
    with output_csv.open("rb") as stream:
        for block in iter(lambda: stream.read(128 * 1024), b""):
            normalized_hash.update(block)
    return {
        "schema": "inverse-earth.usgs-frenchman-flat-local-qc/v1",
        "source_id": SOURCE_ID,
        "source_bytes": record["expected_bytes"],
        "source_sha256": digest.hexdigest(),
        "source_url": record["object_url"],
        "citation": record["citation"],
        "rights_decision": record["rights_decision"],
        "normalized_csv": output_csv.name,
        "normalized_csv_bytes": output_csv.stat().st_size,
        "normalized_csv_sha256": normalized_hash.hexdigest(),
        "normalized_records": valid_rows,
        "flight_sections": flight_headers,
        "date_sections": date_sections,
        "line_sections": sections,
        "per_line_record_counts": row_counts,
        "per_row_date_record_counts": date_counts,
        "per_date_section_record_counts": date_section_counts,
        "row_vs_section_date_mismatch_count": date_mismatch_count,
        "row_vs_section_date_mismatch_examples": date_mismatches,
        "source_channels": bounds,
        "channel_quality_counts": {**missing_channels,
                                   "Mag_nT_implausible_zero_retained": zero_total_field_count},
        "sensor_height_consistency_m": {"min": height_difference_min, "max": height_difference_max,
                                        "definition": "(SensorElev29_ft - NGVD29_USft)*1200/3937 - SensorHt_m"},
        "coordinate_reference": "Published x_UTMmNAD27/y_UTMmNAD27, NAD27 / UTM zone 11N, EPSG:26711.",
        "vertical_reference": "SensorElev29_ft and NGVD29_USft are NGVD29 elevations in US survey feet; NAVD88_USft is a separately named source channel.",
        "magnetic_channels": {
            "Mag_nT": "observed total magnetic field",
            "BaseMag_nT": "base-station total magnetic field",
            "Diurnal_nT": "source-defined total magnetic-field anomaly, observed minus base; preserved as published",
        },
        "missing_value_policy": "Provider '*' tokens in the two magnetic channels and zero-valued absolute Mag_nT sentinels are preserved verbatim and flagged in appended QC columns; they are excluded only from numeric range summaries, never deleted.",
        "reported_local_field": {"intensity_nT": 49638.0, "declination_deg_east": 12.7,
                                 "inclination_deg_down": 61.9, "citation_section": "OFR 2014-1187, Appendix B"},
        "processing": "Strict channel/date/section normalization only; no despiking, correction, leveling, gridding, resampling or inversion.",
        "eligibility": {
            "M04_induced_susceptibility": "not qualified: report identifies normal and reversed magnetized units and does not provide a per-observation magnetic uncertainty model; induced-only forward physics is not an adequate default for remanence-bearing sources.",
            "field_profile_methods": "eligible for documented profile QC and source-location comparisons after source-specific method inputs are independently checked.",
        },
        "published_negative_findings": [
            "USGS reports high noise with steep gradients occurring nearly everywhere.",
            "The reported source-location algorithm recovered sources near the top of the section, within younger alluvium, where multiple magnetic sources could explain them.",
            "The report warns sparse irregular profile lines cannot establish strike or fault continuity.",
        ],
        "parser_version": "frenchman-flat-local-qc/v1",
    }


def run(data_root: Path, *, local_file: Path | None = None) -> dict:
    root = local_data_root(data_root)
    record = load_ledger()[SOURCE_ID]
    _, raw_path, receipt = acquire_source(SOURCE_ID, root=root, local_file=local_file)
    output_dir = root / "data/derived/usgs-frenchman-flat-2014-1187"
    result = parse_archive(root / record["raw_path"], output_dir / "observations.csv", record=record)
    result["acquisition_receipt"] = receipt
    result["verified_raw_storage_key"] = raw_path.relative_to(root).as_posix()
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = output_dir / "qc-manifest.json"
    temporary = manifest.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(manifest)
    result["manifest_path"] = str(manifest)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, help="absolute local data root outside the repository")
    parser.add_argument("--file", type=Path, help="provider file to verify and install as immutable raw data")
    args = parser.parse_args(argv)
    try:
        root = args.data_root or local_data_root()
        result = run(root, local_file=args.file)
    except (OSError, SourceError, FrenchmanError, KeyError) as error:
        print(f"Frenchman Flat QC failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
