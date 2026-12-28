import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
from magnetic_frenchman_profiles import EXPECTED_FIELDS, ProfileBundleError, build_bundle


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    source = tmp_path / "observations.csv"
    rows = [
        {
            "source_line_number": str(10 + i), "survey_line_id": line, "source_date_section": "1999/01/02",
            "x_NCS27CZ_USft": str(i), "y_NCS27CZ_USft": str(i), "NGVD29_USft": "1000",
            "SensorElev29_ft": "1010", "Diurnal_nT": str(2 * i + 1), "Mag_nT": str(50001 + 2 * i),
            "BaseMag_nT": "50000", "Dist": str(i), "Dist1": str(i), "Operator": "test",
            "SensorHt_m": "3.048", "TopConsoleHt_m": "1", "AcqDir": "N", "Time_UTC": f"00:00:0{i}",
            "x_UTMmNAD27": str(1000 + i), "y_UTMmNAD27": str(2000 + i), "NAVD88_USft": "1000",
            "DATE": "01/02/99", "Notes": "", "Diurnal_nT_qc": "present", "Mag_nT_qc": "present",
        }
        for line, offset in (("A", 0), ("B", 3))
        for i in range(offset, offset + 3)
    ]
    with source.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=EXPECTED_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    qc = tmp_path / "qc.json"
    qc.write_text(json.dumps({
        "schema": "inverse-earth.usgs-frenchman-flat-local-qc/v1",
        "source_id": "usgs-frenchman-flat-ground-magnetic",
        "normalized_csv_sha256": digest,
        "normalized_csv_bytes": source.stat().st_size,
        "normalized_records": len(rows),
        "per_line_record_counts": {"A": 3, "B": 3},
        "source_sha256": "a" * 64,
        "source_bytes": 6,
        "source_url": "https://example.org/pinned-source",
        "citation": "USGS test citation",
        "rights_decision": "public domain with attribution",
        "coordinate_reference": "NAD27 / UTM zone 11N",
    }), encoding="utf-8")
    return source, qc


def test_bundle_retains_every_original_row_and_reports_channel_closure(tmp_path: Path) -> None:
    source, qc = _fixture(tmp_path)
    out = tmp_path / "bundle"
    manifest = build_bundle(source, qc, out, preview_limit=25)

    assert manifest["records"] == 6
    assert manifest["profile_count"] == 2
    assert manifest["channel_closure"]["valid_closure_count"] == 6
    assert manifest["channel_closure"]["closure_mean_nT"] == 0
    assert manifest["channel_closure"]["closure_mae_nT"] == 0
    assert manifest["channel_closure"]["closure_within_0_01_nT"] == 6
    for profile in manifest["profiles"]:
        raw = gzip.decompress((out / profile["path"]).read_bytes()).decode("utf-8")
        rows = list(csv.DictReader(raw.splitlines()))
        assert len(rows) == profile["records"] == 3
        assert [int(row["source_line_number"]) for row in rows] == sorted(int(row["source_line_number"]) for row in rows)
        assert hashlib.sha256((out / profile["path"]).read_bytes()).hexdigest() == profile["sha256"]
    overview = json.loads((out / "overview.json").read_text(encoding="utf-8"))
    assert overview["display_decimation"].startswith("This map path uses deterministic source-order preview samples")
    assert sum(len(item["preview_samples"]) for item in overview["profiles"]) == 6


def test_bundle_rejects_changed_normalized_bytes_before_writing(tmp_path: Path) -> None:
    source, qc = _fixture(tmp_path)
    source.write_text(source.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    out = tmp_path / "bundle"
    with pytest.raises(ProfileBundleError, match="SHA-256"):
        build_bundle(source, qc, out)
    assert not out.exists()


def test_bundle_refuses_existing_output_and_zero_preview_limit(tmp_path: Path) -> None:
    source, qc = _fixture(tmp_path)
    out = tmp_path / "bundle"
    out.mkdir()
    with pytest.raises(ProfileBundleError, match="overwrite"):
        build_bundle(source, qc, out)
    with pytest.raises(ProfileBundleError, match="preview limit"):
        build_bundle(source, qc, tmp_path / "other", preview_limit=0)
