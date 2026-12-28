import hashlib
import json

import pytest

import clear_lake_magnetic_qc as qc
from sources import SourceError, load_ledger


def fixture(tmp_path, body):
    path = tmp_path / "magnetic.csv"
    path.write_bytes(body)
    record = {
        "source_id": qc.SOURCE_ID, "rights_decision": "mirror",
        "rights_statement": "Original synthetic test fixture",
        "citation": "Synthetic fixture, not field data", "sha256": "a" * 64,
        "archive_contract": {"selected_members": {qc.MEMBER: {
            "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}}},
    }
    return path, record


def test_reviewed_member_and_rights():
    record = load_ledger()[qc.SOURCE_ID]
    assert record["rights_decision"] == "mirror"
    assert "CC BY 4.0" in record["rights_statement"]
    assert record["archive_contract"]["selected_members"][qc.MEMBER] == {
        "bytes": 28531313,
        "sha256": "400c13f500d8c6163848a300237d062c7d9e978be19a99ee03b6aff3379ddd68",
    }


def test_tile_statistics_preserve_flags_and_limits(tmp_path):
    body = (b",easting,northing,TFMA,zone\n"
            b"0,465100,4259500,-10,10\n"
            b"1,465200,4259600,30,10\n"
            b"2,465200,4259600,100,11\n"
            b"3,465200,4259600,NaN,10\n"
            b"4,0,4259600,3,10\n")
    path, record = fixture(tmp_path, body)
    result = qc.scan(path, record)
    assert result["rows"] == 5 and result["included_rows"] == 3
    assert result["flag_counts"] == {"easting_range": 1, "missing_or_nonfinite": 1}
    assert result["flag_examples"] == [
        {"data_row": 4, "reasons": ["missing_or_nonfinite"]},
        {"data_row": 5, "reasons": ["easting_range"]},
    ]
    assert len(result["tiles"]) == 2
    tile = result["tiles"][0]
    assert (tile["count"], tile["mean_TFMA"], tile["min_TFMA"], tile["max_TFMA"]) == (2, 10, -10, 30)
    assert not result["interpretation"]["modelling_eligible"]
    assert not result["interpretation"]["corrections_applied"]
    assert result == json.loads(qc.canonical(result))


def test_rejects_drift_rights_and_malformed_input(tmp_path, monkeypatch):
    body = b",easting,northing,TFMA,zone\n0,465100,4259500,10,10\n"
    path, record = fixture(tmp_path, body)
    with pytest.raises(SourceError, match="rights"):
        qc.scan(path, {**record, "rights_decision": "provider-link-only"})
    path.write_bytes(body.replace(b",10,10", b",11,10"))
    with pytest.raises(SourceError, match="hash mismatch"):
        qc.scan(path, record)
    for malformed in (b"bad header\n", b",easting,northing,TFMA,zone\n0,1,2\n",
                      b",easting,northing,TFMA,zone\n0,465100,4259500,broken,10\n"):
        path, record = fixture(tmp_path, malformed)
        with pytest.raises(SourceError):
            qc.scan(path, record)
    path, record = fixture(tmp_path, body)
    monkeypatch.setattr(qc, "MAX_ROWS", 0)
    with pytest.raises(SourceError, match="row limit"):
        qc.scan(path, record)
