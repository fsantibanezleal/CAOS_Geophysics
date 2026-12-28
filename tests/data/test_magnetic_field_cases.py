import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from magnetic_field_cases import EXPECTED_FIELDS, SOURCE_ID, audit, holdout_ids


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def make_inventory(root):
    (root / "profiles").mkdir()
    profiles = []
    for index, line in enumerate("ABCDEFGHIJKL", 1):
        path = root / "profiles" / f"{line}.csv.gz"
        with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=EXPECTED_FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerow({"source_line_number": index, "survey_line_id": line})
        compressed = path.read_bytes()
        raw = gzip.decompress(compressed)
        profiles.append({"line_id": line, "path": f"profiles/{line}.csv.gz", "records": 1,
                         "bytes": len(compressed), "sha256": sha(compressed),
                         "uncompressed_bytes": len(raw), "uncompressed_sha256": sha(raw)})
    record = {"sha256": "a" * 64, "expected_bytes": 10, "rights_decision": "mirror"}
    manifest = {"schema": "inverse-earth.usgs-frenchman-flat-profile-bundle/v1",
                "source_id": SOURCE_ID, "source_sha256": record["sha256"], "source_bytes": 10,
                "rights_decision": "mirror", "fields": list(EXPECTED_FIELDS),
                "profiles": profiles, "records": 12, "profile_count": 12}
    path = root / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path, record


def test_full_source_eligibility_and_holdout(tmp_path):
    path, record = make_inventory(tmp_path)
    result = audit(path, source_record=record)
    assert result["records"] == 12
    assert len(result["reserved_profile_ids"]) == 3
    assert result["reserved_profile_ids"] == holdout_ids(list(reversed("ABCDEFGHIJKL")))
    assert result["predictive_score"] is None
    assert not result["field_inversion_eligible"] and not result["geology_truth_known"]
    with (tmp_path / "profiles/A.csv.gz").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="compressed identity"):
        audit(path, source_record=record)


def test_original_and_rights_are_not_assumed(tmp_path):
    path, record = make_inventory(tmp_path)
    original = tmp_path / "original.xyz"
    original.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="original field source"):
        audit(path, source_record=record, original=original)
    record["rights_decision"] = "provider-link-only"
    with pytest.raises(ValueError, match="reviewed source contract"):
        audit(path, source_record=record)


def test_tracked_frenchman_inventory():
    result = audit(ROOT / "data/derived/field/frenchman-flat/manifest.json")
    assert result["records"] == 622185 and len(result["profiles"]) == 29
    assert len(result["reserved_profile_ids"]) == 6
    assert not result["original_bytes_verified"] and result["predictive_score"] is None
