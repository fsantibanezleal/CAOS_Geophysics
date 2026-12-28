"""Source catalogue links, rights and immutable local acquisition receipts."""

import hashlib
import json
from urllib.parse import urlsplit

import pytest

from sources import SourceError, acquire_source, load_ledger


def test_rights_links_and_hash_receipts(tmp_path):
    records = load_ledger()
    for record in records.values():
        assert urlsplit(record["provider_url"]).scheme == "https"
        assert record["rights_statement"] and record["citation"]
        if record["object_url"]:
            assert urlsplit(record["object_url"]).scheme == "https"
        if record["acquisition"] in {"fetch", "manual"}:
            assert record["expected_bytes"] > 0
            assert len(record["sha256"]) == 64
            assert record["raw_path"].startswith("data/downloads/")
        if record["acquisition"] == "provider-link":
            assert record["rights_decision"] == "provider-link-only"
            assert record["raw_path"] is None

    # A controlled provider object tests byte identity without asserting that
    # any third-party URL is currently reachable or grants redistribution.
    payload = b"authored source control\n"
    record = dict(records["simpeg-gravity"], source_id="catalogue-control",
                  acquisition="manual", expected_bytes=len(payload),
                  sha256=hashlib.sha256(payload).hexdigest(),
                  raw_path="data/downloads/catalogue-control.tar.gz")
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}), encoding="utf-8")
    incoming = tmp_path / "incoming.bin"
    incoming.write_bytes(payload)
    _, raw, receipt = acquire_source("catalogue-control", local_file=incoming, root=tmp_path, ledger_path=ledger)
    assert raw.read_bytes() == payload
    assert receipt["sha256"] == hashlib.sha256(payload).hexdigest()
    assert receipt["rights_decision"] == "provider-link-only"
    assert acquire_source("catalogue-control", root=tmp_path, ledger_path=ledger)[2] == receipt
    incoming.write_bytes(b"changed source")
    with pytest.raises(SourceError):
        acquire_source("catalogue-control", local_file=incoming, root=tmp_path, ledger_path=ledger)
    assert raw.read_bytes() == payload
