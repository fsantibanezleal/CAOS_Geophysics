"""Build a deterministic, profile-addressable browser bundle from Frenchman Flat QC."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import shutil
import sys
import tempfile

from sources import local_data_root


SOURCE_ID = "usgs-frenchman-flat-ground-magnetic"
SCHEMA = "inverse-earth.usgs-frenchman-flat-profile-bundle/v1"
EXPECTED_FIELDS = (
    "source_line_number", "survey_line_id", "source_date_section",
    "x_NCS27CZ_USft", "y_NCS27CZ_USft", "NGVD29_USft", "SensorElev29_ft",
    "Diurnal_nT", "Mag_nT", "BaseMag_nT", "Dist", "Dist1", "Operator",
    "SensorHt_m", "TopConsoleHt_m", "AcqDir", "Time_UTC", "x_UTMmNAD27",
    "y_UTMmNAD27", "NAVD88_USft", "DATE", "Notes", "Diurnal_nT_qc", "Mag_nT_qc",
)
LINE_ID = re.compile(r"^[A-Z]{1,4}$")
US_SURVEY_FOOT_M = 1200.0 / 3937.0


class ProfileBundleError(ValueError):
    """The normalized survey does not match its QC manifest or output contract."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _number(row: dict[str, str], field: str) -> float | None:
    value = row[field]
    if value == "*":
        return None
    number = float(value)
    if not math.isfinite(number):
        raise ProfileBundleError(f"{field} contains a non-finite value")
    return number


def _preview(row: dict[str, str], source_row_index: int) -> dict:
    easting = _number(row, "x_UTMmNAD27")
    northing = _number(row, "y_UTMmNAD27")
    field = _number(row, "Diurnal_nT")
    return {
        "source_row_index": source_row_index,
        "line_id": row["survey_line_id"],
        "easting_m": easting,
        "northing_m": northing,
        "diurnal_nT": field,
    }


def build_bundle(normalized_csv: Path, qc_manifest: Path, output_dir: Path, *, preview_limit: int = 220,
                 staging_dir: Path | None = None, replace_existing: bool = False) -> dict:
    """Split all full-resolution rows by original profile; make only the map preview sparse."""
    normalized_csv, qc_manifest, output_dir = map(Path, (normalized_csv, qc_manifest, output_dir))
    if normalized_csv.is_symlink() or not normalized_csv.is_file() or qc_manifest.is_symlink() or not qc_manifest.is_file():
        raise ProfileBundleError("normalized CSV and QC manifest must be regular files")
    if output_dir.is_symlink() or (output_dir.exists() and not replace_existing):
        raise ProfileBundleError(f"refusing to overwrite existing bundle directory: {output_dir}")
    if output_dir.exists() and not output_dir.is_dir():
        raise ProfileBundleError("existing bundle output is not a regular directory")
    if not 25 <= preview_limit <= 1000:
        raise ProfileBundleError("preview limit must be between 25 and 1000 points per profile")
    qc = json.loads(qc_manifest.read_text(encoding="utf-8"))
    if qc.get("schema") != "inverse-earth.usgs-frenchman-flat-local-qc/v1" or qc.get("source_id") != SOURCE_ID:
        raise ProfileBundleError("QC manifest schema or source identity is not Frenchman Flat v1")
    normalized_hash = _sha256(normalized_csv)
    if normalized_hash != qc.get("normalized_csv_sha256") or normalized_csv.stat().st_size != qc.get("normalized_csv_bytes"):
        raise ProfileBundleError("normalized CSV size or SHA-256 differs from the independent QC manifest")
    if not isinstance(qc.get("normalized_records"), int) or qc["normalized_records"] < 1:
        raise ProfileBundleError("QC manifest has no valid normalized record count")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(staging_dir) if staging_dir is not None else output_dir.parent
    staging.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="frenchman-profiles-", dir=staging))
    try:
        profiles_dir = work / "profiles"
        profiles_dir.mkdir()
        files: dict[str, io.TextIOWrapper] = {}
        gzip_streams: dict[str, gzip.GzipFile] = {}
        raw_streams: dict[str, object] = {}
        writers: dict[str, csv.DictWriter] = {}
        counts: dict[str, int] = {}
        preview_candidates: dict[str, list[dict]] = {}
        overview_counts: dict[str, int] = {}
        channel_stats: dict[str, dict[str, float | int]] = {}
        all_stats = {"valid_closure_count": 0, "closure_sum_nT": 0.0, "closure_mae_nT": 0.0,
                     "closure_max_abs_nT": 0.0, "closure_within_0_01_nT": 0}
        last_source_row = 0

        def close_profile(line_id: str) -> None:
            files[line_id].flush()
            files[line_id].close()
            gzip_streams[line_id].close()
            raw_streams[line_id].close()

        with normalized_csv.open("r", encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            if tuple(reader.fieldnames or ()) != EXPECTED_FIELDS:
                raise ProfileBundleError("normalized CSV columns differ from the source-bound Frenchman contract")
            for row in reader:
                line_id = row["survey_line_id"]
                if not LINE_ID.fullmatch(line_id):
                    raise ProfileBundleError(f"invalid source profile identifier {line_id!r}")
                try:
                    source_row = int(row["source_line_number"])
                except ValueError as error:
                    raise ProfileBundleError("source line number is not an integer") from error
                if source_row <= last_source_row:
                    raise ProfileBundleError("source line numbers are not strictly increasing")
                last_source_row = source_row
                if line_id not in files:
                    path = profiles_dir / f"{line_id}.csv.gz"
                    raw = path.open("wb")
                    compressed = gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0)
                    text = io.TextIOWrapper(compressed, encoding="utf-8", newline="")
                    writer = csv.DictWriter(text, fieldnames=EXPECTED_FIELDS, lineterminator="\n")
                    writer.writeheader()
                    files[line_id], gzip_streams[line_id], raw_streams[line_id], writers[line_id] = text, compressed, raw, writer
                    counts[line_id] = 0
                    preview_candidates[line_id] = []
                    channel_stats[line_id] = {"valid_closure_count": 0, "closure_sum_nT": 0.0,
                                              "closure_mae_nT": 0.0, "closure_max_abs_nT": 0.0,
                                              "closure_within_0_01_nT": 0,
                                              "sensor_height_min_m": math.inf,
                                              "sensor_height_max_m": -math.inf}
                writers[line_id].writerow(row)
                counts[line_id] += 1
                overview_counts[line_id] = counts[line_id]
                source_index = counts[line_id] - 1
                if source_index % max(1, math.ceil(qc["per_line_record_counts"][line_id] / preview_limit)) == 0:
                    preview_candidates[line_id].append(_preview(row, source_index))
                stats = channel_stats[line_id]
                height = _number(row, "SensorHt_m")
                if height is not None:
                    stats["sensor_height_min_m"] = min(stats["sensor_height_min_m"], height)
                    stats["sensor_height_max_m"] = max(stats["sensor_height_max_m"], height)
                observed, base, diurnal = (_number(row, name) for name in ("Mag_nT", "BaseMag_nT", "Diurnal_nT"))
                if observed is not None and base is not None and diurnal is not None and observed != 0.0:
                    residual = observed - base - diurnal
                    for target in (stats, all_stats):
                        target["valid_closure_count"] += 1
                        target["closure_sum_nT"] = target.get("closure_sum_nT", 0.0) + residual
                        target["closure_mae_nT"] += abs(residual)
                        target["closure_max_abs_nT"] = max(target["closure_max_abs_nT"], abs(residual))
                        target["closure_within_0_01_nT"] += int(abs(residual) <= 0.01)

        for line_id in list(files):
            close_profile(line_id)
            stats = channel_stats[line_id]
            n = stats.pop("valid_closure_count")
            total = stats.pop("closure_sum_nT")
            stats["closure_mean_nT"] = total / n if n else None
            stats["closure_mae_nT"] = stats["closure_mae_nT"] / n if n else None
            stats["sensor_height_min_m"] = None if math.isinf(stats["sensor_height_min_m"]) else stats["sensor_height_min_m"]
            stats["sensor_height_max_m"] = None if math.isinf(stats["sensor_height_max_m"]) else stats["sensor_height_max_m"]
            stats["profile_sha256"] = _sha256(profiles_dir / f"{line_id}.csv.gz")
            stats["profile_bytes"] = (profiles_dir / f"{line_id}.csv.gz").stat().st_size
            uncompressed_digest = hashlib.sha256()
            uncompressed_bytes = 0
            with gzip.open(profiles_dir / f"{line_id}.csv.gz", "rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    uncompressed_digest.update(block)
                    uncompressed_bytes += len(block)
            stats["profile_uncompressed_sha256"] = uncompressed_digest.hexdigest()
            stats["profile_uncompressed_bytes"] = uncompressed_bytes
        n = all_stats.pop("valid_closure_count")
        total = all_stats.pop("closure_sum_nT")
        all_stats["valid_closure_count"] = n
        all_stats["closure_mean_nT"] = total / n if n else None
        all_stats["closure_mae_nT"] = all_stats["closure_mae_nT"] / n if n else None
        if sum(counts.values()) != qc["normalized_records"] or counts != qc["per_line_record_counts"]:
            raise ProfileBundleError("profile bundle row totals differ from the source QC manifest")

        overview = {
            "schema": "inverse-earth.usgs-frenchman-flat-map-overview/v1",
            "source_id": SOURCE_ID,
            "source_sha256": qc["source_sha256"],
            "coordinate_reference": qc["coordinate_reference"],
            "display_decimation": "This map path uses deterministic source-order preview samples only; it is not a processed or gridded field. The selected profile download retains every observation.",
            "profiles": [{"line_id": line_id, "sample_count": counts[line_id],
                          "preview_samples": preview_candidates[line_id],
                          "profile_path": f"profiles/{line_id}.csv.gz",
                          **channel_stats[line_id]} for line_id in sorted(counts)],
        }
        (work / "overview.json").write_text(json.dumps(overview, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
        manifest = {
            "schema": SCHEMA,
            "source_id": SOURCE_ID,
            "citation": qc["citation"],
            "source_url": qc["source_url"],
            "rights_decision": qc["rights_decision"],
            "source_bytes": qc["source_bytes"],
            "source_sha256": qc["source_sha256"],
            "normalized_csv_bytes": qc["normalized_csv_bytes"],
            "normalized_csv_sha256": normalized_hash,
            "records": sum(counts.values()),
            "profile_count": len(counts),
            "fields": list(EXPECTED_FIELDS),
            "profile_order": "Each profile CSV retains every normalized row in original provider order; source_line_number is strictly increasing within the original archive.",
            "channel_closure": {
                "equation": "Mag_nT - BaseMag_nT - Diurnal_nT",
                "definition": "Source report defines Diurnal_nT as observed minus base. This residual is independently recomputed, not substituted into source rows.",
                **all_stats,
            },
            "profiles": [{"line_id": line_id, "records": counts[line_id],
                          "path": f"profiles/{line_id}.csv.gz",
                          "bytes": channel_stats[line_id]["profile_bytes"],
                          "sha256": channel_stats[line_id]["profile_sha256"],
                          "uncompressed_bytes": channel_stats[line_id]["profile_uncompressed_bytes"],
                          "uncompressed_sha256": channel_stats[line_id]["profile_uncompressed_sha256"]}
                         for line_id in sorted(counts)],
            "overview": {"path": "overview.json", "records": sum(len(p["preview_samples"]) for p in overview["profiles"])},
            "limitations": [
                "This bundle is exact source-row access and descriptive quality analysis; it is not corrected, leveled, gridded, upward-continued or inverted.",
                "The source archive marks 177,420 row dates that differ from their enclosing date-section headers; both remain in source rows.",
                "The report identifies strong noise, remanent magnetization and nonunique shallow solutions; these data do not qualify an induced-only susceptibility inversion.",
            ],
        }
        (work / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if output_dir.exists():
            if not replace_existing:
                raise ProfileBundleError(f"refusing to overwrite existing bundle directory: {output_dir}")
            backup = Path(tempfile.mkdtemp(prefix="frenchman-profiles-backup-", dir=staging))
            backup.rmdir()
            output_dir.replace(backup)
            try:
                work.replace(output_dir)
            except BaseException:
                backup.replace(output_dir)
                raise
            shutil.rmtree(backup)
        else:
            work.replace(output_dir)
        return manifest
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, help="absolute local data root outside the repository")
    parser.add_argument("--input", type=Path, help="normalized CSV produced by magnetic_frenchman_flat.py")
    parser.add_argument("--qc-manifest", type=Path, help="QC manifest produced by magnetic_frenchman_flat.py")
    parser.add_argument("--output-dir", type=Path, help="new compact artifact directory under the repository data/derived tree")
    parser.add_argument("--replace", action="store_true", help="replace the named existing profile artifact after building the new bundle")
    args = parser.parse_args(argv)
    root = args.data_root or local_data_root()
    source_dir = root / "data/derived/usgs-frenchman-flat-2014-1187"
    repo = Path(__file__).resolve().parents[1]
    try:
        result = build_bundle(
            args.input or source_dir / "observations.csv",
            args.qc_manifest or source_dir / "qc-manifest.json",
            args.output_dir or repo / "data/derived/field/frenchman-flat",
            staging_dir=root / "_Temp/frenchman-profiles",
            replace_existing=args.replace,
        )
    except (OSError, ProfileBundleError, KeyError, ValueError, json.JSONDecodeError) as error:
        print(f"Frenchman Flat profile bundle failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
