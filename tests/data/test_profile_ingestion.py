"""Local acquisition to profile QC derivatives, with no network or inversion."""
import hashlib
import json

import pytest

from ingest import ingest_source
from profile_ingestion import ProfileIngestionError, ingest_profile
from sources import load_ledger


OHM = ("# A Wenner array with 2m was applied.\n8# Number of sensors\n#x z\n"
       + "".join(f"{2*i} 0\n" for i in range(8))
       + "5# Number of data\n#a b m n R\n"
       + "".join(f"{i+1} {i+4} {i+2} {i+3} {1+i/10}\n" for i in range(5))).encode()
SGT = ("5 # shot/geophone points\n#x y\n0 0\n1 0\n2 0.1\n3 0\n4 0\n"
       "4 # measurements\n#s g t\n1 2 0.001\n1 3 0.002\n3 1 0.0021\n5 3 0.002\n").encode()


@pytest.mark.parametrize("source_id,raw,suffix,arrays,count", [
    ("pygimli-slagdump", OHM, ".ohm", "abmn_zero_based", 5),
    ("pygimli-koenigsee", SGT, ".sgt", "shot_geophone_zero_based", 4),
])
def test_source_bound_profile_derivative(tmp_path, source_id, raw, suffix, arrays, count):
    record = dict(load_ledger()[source_id])
    record.update(expected_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                  raw_path=f"data/downloads/test/profile{suffix}")
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}), encoding="utf-8")
    original = tmp_path / f"input{suffix}"
    original.write_bytes(raw)
    receipt = ingest_source(source_id, local_file=original, root=tmp_path, ledger_path=ledger)
    output = tmp_path / receipt["dataset_path"]
    encoded = output.read_bytes()
    assert hashlib.sha256(encoded).hexdigest() == receipt["dataset_sha256"]
    dataset = json.loads(encoded)
    assert len(dataset["arrays"][arrays]) == count
    assert dataset["source"]["sha256"] == record["sha256"]
    assert dataset["source"]["rights_decision"] == "provider-link-only"
    assert dataset["uncertainty"]["values"] is None
    assert dataset["inversion_performed"] is False and dataset["model_eligible"] is False
    assert ingest_source(source_id, root=tmp_path, ledger_path=ledger) == receipt
    output.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="immutable profile derivative"):
        ingest_source(source_id, root=tmp_path, ledger_path=ledger)
    assert output.read_bytes() == b"tampered"


def test_original_rechecked_before_parsing(tmp_path):
    original = tmp_path / "survey.ohm"
    original.write_bytes(OHM)
    record = dict(load_ledger()["pygimli-slagdump"])
    with pytest.raises(ProfileIngestionError, match="SHA-256"):
        ingest_profile(record, original, tmp_path)
    assert not (tmp_path / "data/raw/processed").exists()
