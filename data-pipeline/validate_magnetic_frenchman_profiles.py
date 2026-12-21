"""Independently compare every browser profile row with the pinned normalized source."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

from magnetic_frenchman_profiles import EXPECTED_FIELDS, SOURCE_ID
from sources import local_data_root


class ValidationError(ValueError):
    """The profile artifacts do not reproduce the exact normalized source rows."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate(normalized_csv: Path, qc_manifest_path: Path, bundle_root: Path) -> dict:
    qc = json.loads(qc_manifest_path.read_text(encoding="utf-8"))
    manifest_path = bundle_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if qc.get("source_id") != SOURCE_ID or manifest.get("source_id") != SOURCE_ID:
        raise ValidationError("source identity is not the pinned Frenchman Flat survey")
    if sha256(normalized_csv) != qc.get("normalized_csv_sha256"):
        raise ValidationError("normalized source does not match its QC hash")
    if manifest.get("normalized_csv_sha256") != qc.get("normalized_csv_sha256"):
        raise ValidationError("profile manifest does not bind the normalized source hash")
    if tuple(manifest.get("fields", ())) != EXPECTED_FIELDS:
        raise ValidationError("profile artifact columns differ from the canonical normalized source")
    profiles = {profile["line_id"]: profile for profile in manifest.get("profiles", [])}
    if len(profiles) != manifest.get("profile_count") or set(profiles) != set(qc.get("line_sections", [])):
        raise ValidationError("profile inventory differs from the pinned source QC manifest")

    readers: dict[str, tuple[gzip.GzipFile, csv.DictReader]] = {}
    try:
        for line_id, profile in profiles.items():
            path = bundle_root / profile["path"]
            if path.is_symlink() or not path.is_file() or path.stat().st_size != profile["bytes"] or sha256(path) != profile["sha256"]:
                raise ValidationError(f"profile {line_id}: compressed artifact bytes or SHA-256 differ")
            stream = gzip.open(path, "rt", encoding="utf-8", newline="")
            reader = csv.DictReader(stream)
            if tuple(reader.fieldnames or ()) != EXPECTED_FIELDS:
                raise ValidationError(f"profile {line_id}: CSV columns differ from the canonical contract")
            readers[line_id] = (stream, reader)

        row_counts = {line_id: 0 for line_id in profiles}
        valid = 0
        total = absolute = maximum = 0.0
        within = 0
        with normalized_csv.open("r", encoding="utf-8", newline="") as source:
            source_reader = csv.DictReader(source)
            if tuple(source_reader.fieldnames or ()) != EXPECTED_FIELDS:
                raise ValidationError("normalized source columns differ from the canonical contract")
            for source_row in source_reader:
                line_id = source_row["survey_line_id"]
                if line_id not in readers:
                    raise ValidationError(f"source row names an unknown profile {line_id}")
                profile_row = next(readers[line_id][1], None)
                if profile_row != source_row:
                    raise ValidationError(f"profile {line_id} does not reproduce source row {source_row['source_line_number']}")
                row_counts[line_id] += 1
                observed = source_row["Mag_nT"]
                base = source_row["BaseMag_nT"]
                diurnal = source_row["Diurnal_nT"]
                if "*" not in (observed, base, diurnal) and float(observed) != 0.0:
                    residual = float(observed) - float(base) - float(diurnal)
                    valid += 1
                    total += residual
                    absolute += abs(residual)
                    maximum = max(maximum, abs(residual))
                    within += int(abs(residual) <= 0.01)
        for line_id, profile in profiles.items():
            if row_counts[line_id] != profile["records"] or row_counts[line_id] != qc["per_line_record_counts"][line_id]:
                raise ValidationError(f"profile {line_id} row count differs from both source ledgers")
            if next(readers[line_id][1], None) is not None:
                raise ValidationError(f"profile {line_id} contains extra rows beyond its source profile")

        closure = manifest["channel_closure"]
        measured = {"valid_closure_count": valid, "closure_mean_nT": total / valid,
                    "closure_mae_nT": absolute / valid, "closure_max_abs_nT": maximum,
                    "closure_within_0_01_nT": within}
        for key, value in measured.items():
            stored = closure.get(key)
            if isinstance(value, float):
                if not isinstance(stored, (int, float)) or not math.isclose(value, stored, rel_tol=1e-12, abs_tol=1e-12):
                    raise ValidationError(f"independent channel closure differs at {key}: {value} != {stored}")
            elif stored != value:
                raise ValidationError(f"independent channel closure differs at {key}: {value} != {stored}")
        return {"status": "pass", "source_id": SOURCE_ID, "normalized_source_sha256": qc["normalized_csv_sha256"],
                "records_compared": sum(row_counts.values()), "profiles_compared": len(profiles),
                "per_profile_rows": row_counts, "independent_channel_closure": measured}
    finally:
        for stream, _ in readers.values():
            stream.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, help="absolute local data root outside the repository")
    parser.add_argument("--bundle", type=Path, help="profile bundle directory; defaults to the canonical repo artifact")
    args = parser.parse_args(argv)
    root = args.data_root or local_data_root()
    source_root = root / "data/derived/usgs-frenchman-flat-2014-1187"
    repo = Path(__file__).resolve().parents[1]
    try:
        report = validate(source_root / "observations.csv", source_root / "qc-manifest.json",
                          args.bundle or repo / "data/derived/field/frenchman-flat")
    except (OSError, KeyError, ValueError, json.JSONDecodeError, ValidationError, StopIteration) as error:
        print(f"Frenchman Flat profile validation failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
