"""Read-only audit controls for source custody."""

import importlib.util
import json
from pathlib import Path

import pytest

from sources import acquire_source, load_ledger

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("source_custody_audit", ROOT / "scripts/audit_local_source_custody.py")
audit_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_module)


def test_audit_never_creates_or_repairs_missing_receipts(tmp_path, monkeypatch):
    import hashlib
    record = dict(load_ledger()["simpeg-gravity"], source_id="audit-control", acquisition="manual",
                  expected_bytes=4, sha256=hashlib.sha256(b"test").hexdigest(),
                  raw_path="data/downloads/audit-control.tar.gz")
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps({"schema": "inverse-earth.sources/v2", "sources": [record]}))
    root = tmp_path / "data-root"
    incoming = tmp_path / "input.bin"
    incoming.write_bytes(b"test")
    monkeypatch.setattr(audit_module, "load_ledger", lambda: {"audit-control": record})
    assert audit_module.audit(root)["sources"][0]["state"] == "missing-local-object-or-receipt"
    assert not root.exists()
    _, raw, _ = acquire_source("audit-control", root=root, local_file=incoming, ledger_path=ledger)
    receipt = root / "data/raw/acquisition/audit-control.json"
    saved = receipt.read_bytes()
    assert audit_module.audit(root)["sources"][0]["state"] == "verified-local"
    raw.write_bytes(b"oops")
    assert audit_module.audit(root)["sources"][0]["state"] == "invalid"
    assert receipt.read_bytes() == saved
    raw.write_bytes(b"test")
    receipt.unlink()
    assert audit_module.audit(root)["sources"][0]["state"] == "missing-local-object-or-receipt"
    assert not receipt.exists()
