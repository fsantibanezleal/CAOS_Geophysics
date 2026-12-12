import csv
import hashlib
from pathlib import Path

import pytest

from magnetic_taos_qc import SOURCE_COLUMNS, TaosError, parse_archive


def _row(line_id: int, fiducial: float) -> bytes:
    values = [
        str(line_id), "90", "30", "500000.00", "4000000.00", "500050.00", "3999800.00",
        "-105.0000000", "36.0000000", f"{fiducial:.1f}", "2003/10/28", "10.0",
        "100.0", "2000.0", "51000.00", "-10.00", "-11.00", "1900.0", "1.50",
    ]
    assert len(values) == len(SOURCE_COLUMNS)
    return (" ".join(values) + "\n").encode("ascii")


def _fixture(tmp_path: Path):
    raw = (b"/ Taos test archive\n"
           b"Line 100\n" + _row(100, 1.0)
           + b" 100 90 30 500000 4000000 500050 3999800 -105 36\x00truncated\n"
           + b"Tie 200\n" + _row(200, 2.0))
    source = tmp_path / "source.asc"
    source.write_bytes(raw)
    record = {
        "expected_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "record_count": 2,
        "known_truncated_records": 1,
        "known_truncated_line": 4,
        "known_truncated_line_id": "100",
        "expected_sections": {"flight": 1, "tie": 1},
        "object_url": "https://example.org/taos.asc",
        "citation": "Test archive",
        "rights_decision": "provider-link-only",
    }
    return source, record


def test_normalizes_all_valid_channels_and_records_the_one_pinned_omission(tmp_path):
    source, record = _fixture(tmp_path)
    output = tmp_path / "normalized.csv"
    result = parse_archive(source, output, record=record)

    assert result["normalized_records"] == 2
    assert result["source_sections"] == {"flight": 1, "tie": 1}
    assert result["record_counts"] == {"flight": 1, "tie": 1}
    assert result["malformed_records_excluded"] == [{
        "source_line_number": 4, "line_id": "100", "role": "flight",
        "reason": "embedded NUL bytes truncate the 19-channel row",
        "raw_line_bytes": 58, "nul_bytes": 1,
    }]
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 2
    assert [row["line_role"] for row in rows] == ["flight", "tie"]
    assert [row["MAG2_GL"] for row in rows] == ["-11.00", "-11.00"]
    assert result["channels"]["MAGR"]["min"] == 51000.0
    assert result["channels"]["RALT_ML"]["unit"] == "m"
    assert "sensor altitude/lever arm not established" in result["channel_semantics"]["RALT_ML"]
    assert "QC-only" in result["eligibility"]


def test_refuses_any_unpinned_truncated_or_nonfinite_record(tmp_path):
    source, record = _fixture(tmp_path)
    raw = source.read_bytes().replace(_row(200, 2.0), b"200 90 30 NaN\n")
    source.write_bytes(raw)
    record["expected_bytes"] = len(raw)
    record["sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(TaosError, match="expected 19 channels"):
        parse_archive(source, tmp_path / "normalized.csv", record=record)


def test_refuses_changed_digest_and_does_not_replace_existing_output(tmp_path):
    source, record = _fixture(tmp_path)
    output = tmp_path / "normalized.csv"
    output.write_text("previous\n", encoding="utf-8")
    record["sha256"] = "0" * 64
    with pytest.raises(TaosError, match="SHA-256"):
        parse_archive(source, output, record=record)
    assert output.read_text(encoding="utf-8") == "previous\n"
