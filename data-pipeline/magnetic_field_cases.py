"""Verify full Frenchman Flat field inventory and predeclare profile holdouts.

This is an eligibility audit. No field inversion or predictive score is inferred
from the source's QC channels. Holdout membership depends only on profile IDs.
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

from magnetic_frenchman_profiles import EXPECTED_FIELDS, LINE_ID, SOURCE_ID
from sources import load_ledger

SCHEMA = "magnetic-field-inventory-audit-1"
REVIEWED_MANIFEST_SHA256 = "5e66fd3e0d003fae6c17178cca2fe45ada4a50d404e373810a3adcd3dc4c61fb"


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def holdout_ids(ids):
    if len(ids) < 12 or len(set(ids)) != len(ids) or any(not LINE_ID.fullmatch(i) for i in ids):
        raise ValueError("at least twelve distinct source profiles required")
    ordered = sorted(ids, key=lambda i: (hashlib.sha256(
        ("frenchman-field-holdout-1|104729|" + i).encode("ascii")).hexdigest(), i))
    return ordered[:math.ceil(len(ordered) / 5)]


def audit(manifest_path, *, source_record=None, original=None):
    manifest_path = Path(manifest_path)
    root = manifest_path.parent.resolve()
    manifest = json.loads(manifest_path.read_bytes())
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    if source_record is None and hashlib.sha256(canonical).hexdigest() != REVIEWED_MANIFEST_SHA256:
        raise ValueError("field profile manifest differs from the reviewed tracked inventory")
    record = source_record or load_ledger()[SOURCE_ID]
    if (manifest.get("schema") != "inverse-earth.usgs-frenchman-flat-profile-bundle/v1"
        or manifest.get("source_id") != SOURCE_ID or manifest.get("fields") != list(EXPECTED_FIELDS)
        or manifest.get("source_sha256") != record["sha256"]
        or manifest.get("source_bytes") != record["expected_bytes"]
        or manifest.get("rights_decision") != record["rights_decision"]):
        raise ValueError("field manifest does not match the reviewed source contract")
    original_verified = False
    if original is not None:
        original = Path(original)
        if original.is_symlink() or original.stat().st_size != record["expected_bytes"] or file_hash(original) != record["sha256"]:
            raise ValueError("original field source differs from ledger")
        original_verified = True
    profiles = manifest["profiles"]
    held = holdout_ids([p["line_id"] for p in profiles])
    source_rows = set()
    results = []
    for profile in profiles:
        line = profile["line_id"]
        if profile["path"] != f"profiles/{line}.csv.gz":
            raise ValueError("unexpected profile member path")
        path = root / profile["path"]
        if path.is_symlink() or not path.resolve().is_relative_to(root) or path.stat().st_size != profile["bytes"] or file_hash(path) != profile["sha256"]:
            raise ValueError(f"profile {line} compressed identity mismatch")
        digest = hashlib.sha256()
        byte_count = 0
        def decoded_lines(stream):
            nonlocal byte_count
            for raw in stream:
                byte_count += len(raw)
                if byte_count > profile["uncompressed_bytes"]:
                    raise ValueError(f"profile {line} exceeds declared size")
                digest.update(raw)
                yield raw.decode("utf-8")
        count, previous = 0, 0
        with gzip.open(path, "rb") as stream:
            reader = csv.DictReader(decoded_lines(stream))
            if tuple(reader.fieldnames or ()) != EXPECTED_FIELDS:
                raise ValueError(f"profile {line} columns differ")
            for row in reader:
                number = int(row["source_line_number"])
                if row["survey_line_id"] != line or number <= previous or number in source_rows:
                    raise ValueError(f"profile {line} has duplicate or unordered source rows")
                source_rows.add(number)
                previous = number
                count += 1
        if count != profile["records"] or byte_count != profile["uncompressed_bytes"] or digest.hexdigest() != profile["uncompressed_sha256"]:
            raise ValueError(f"profile {line} uncompressed identity or count mismatch")
        results.append({"line_id": line, "records": count,
                        "role": "reserved_not_scored" if line in held else "development"})
    if len(source_rows) != manifest["records"] or len(results) != manifest["profile_count"]:
        raise ValueError("full survey inventory count mismatch")
    return {"schema": SCHEMA, "source_id": SOURCE_ID, "source_sha256": record["sha256"],
            "manifest_sha256": file_hash(manifest_path), "original_bytes_verified": original_verified,
            "rights_decision": record["rights_decision"], "records": len(source_rows),
            "profiles": results, "reserved_profile_ids": held,
            "partition_policy": "profile-ID hash, seed 104729; no measurements used",
            "predictive_score": None, "field_inversion_eligible": False,
            "reasons": ["No independently established per-observation magnetic uncertainty",
                        "Published remanent magnetization conflicts with induced-only inversion",
                        "Existing public QC is not a previously unseen independent predictive holdout"],
            "geology_truth_known": False, "method_accepted": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--original", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.manifest, original=args.original)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
