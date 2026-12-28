import csv
import hashlib
from pathlib import Path

import pytest

from magnetic_frenchman_flat import FIELDS, FrenchmanError, parse_archive


def _record_line(date="09/24/10", note='""'):
    fields = [
        "715087.80", "772067.81", "3322.870", "3329.89", "-11.03",
        "49461.43", "49472.46", "7526.31", "0.00", "ECE", "2.140",
        "1.15", "SN", "15:56:01.70", "595250.53", "4080659.57",
        "3325.721", date, note,
    ]
    assert len(fields) == len(FIELDS)
    return (" ".join(fields) + "\n").encode("ascii")


def _fixture(tmp_path: Path):
    raw = (b"/ pinned fixture\n//Flight 0\n//Date 2010/09/24\nLine A\n"
           + _record_line())
    source = tmp_path / "source.xyz"
    source.write_bytes(raw)
    record = {
        "expected_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "record_count": 1,
        "expected_line_sections": 1,
        "expected_date_sections": 1,
        "object_url": "https://example.org/frenchman.xyz",
        "citation": "Test source",
        "rights_decision": "mirror",
    }
    return source, record


def test_preserves_profile_fields_and_binds_source_date_and_sensor_height(tmp_path):
    source, record = _fixture(tmp_path)
    output = tmp_path / "normalized.csv"
    result = parse_archive(source, output, record=record)

    assert result["normalized_records"] == 1
    assert result["line_sections"] == ["A"]
    assert result["flight_sections"] == 1
    assert result["per_line_record_counts"] == {"A": 1}
    assert result["per_row_date_record_counts"] == {"2010/09/24": 1}
    assert result["per_date_section_record_counts"] == {"2010/09/24": 1}
    assert abs(result["sensor_height_consistency_m"]["min"]) < 0.01
    assert result["reported_local_field"] == {
        "intensity_nT": 49638.0, "declination_deg_east": 12.7,
        "inclination_deg_down": 61.9, "citation_section": "OFR 2014-1187, Appendix B",
    }
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1
    assert rows[0]["survey_line_id"] == "A"
    assert rows[0]["source_date_section"] == "2010/09/24"
    assert rows[0]["Diurnal_nT"] == "-11.03"
    assert rows[0]["SensorHt_m"] == "2.140"
    assert "not qualified" in result["eligibility"]["M04_induced_susceptibility"]


def test_preserves_row_date_when_it_disagrees_with_source_date_section(tmp_path):
    source, record = _fixture(tmp_path)
    source.write_bytes(source.read_bytes().replace(b"09/24/10", b"09/23/10"))
    record["expected_bytes"] = source.stat().st_size
    record["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    output = tmp_path / "normalized.csv"
    result = parse_archive(source, output, record=record)
    assert result["normalized_records"] == 1
    assert result["row_vs_section_date_mismatch_count"] == 1
    assert result["row_vs_section_date_mismatch_examples"] == [{
        "source_line_number": 5, "line_id": "A",
        "date_section": "2010/09/24", "row_date": "2010/09/23",
    }]
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[0]["source_date_section"] == "2010/09/24"
    assert rows[0]["DATE"] == "09/23/10"


def test_rejects_unpinned_source_bytes_before_processing(tmp_path):
    source, record = _fixture(tmp_path)
    record["sha256"] = "f" * 64
    with pytest.raises(FrenchmanError, match="SHA-256"):
        parse_archive(source, tmp_path / "normalized.csv", record=record)


def test_preserves_provider_missing_markers_and_flags_zero_total_field(tmp_path):
    source, record = _fixture(tmp_path)
    raw = source.read_bytes().replace(b"-11.03", b"*").replace(b"49461.43", b"0.00")
    source.write_bytes(raw)
    record["expected_bytes"] = len(raw)
    record["sha256"] = hashlib.sha256(raw).hexdigest()
    result = parse_archive(source, tmp_path / "normalized.csv", record=record)

    assert result["channel_quality_counts"] == {
        "Diurnal_nT": 1, "Mag_nT": 0, "Mag_nT_implausible_zero_retained": 1,
    }
    with (tmp_path / "normalized.csv").open(newline="", encoding="utf-8") as stream:
        row = next(csv.DictReader(stream))
    assert row["Diurnal_nT"] == "*"
    assert row["Diurnal_nT_qc"] == "missing_provider_marker"
    assert row["Mag_nT"] == "0.00"
    assert row["Mag_nT_qc"] == "implausible_zero_total_field_retained"
