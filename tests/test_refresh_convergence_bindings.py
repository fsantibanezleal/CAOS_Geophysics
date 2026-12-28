import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from refresh_convergence_bindings import refresh


def test_refresh_preserves_receipts_and_never_promotes(tmp_path):
    (tmp_path / "docs/design").mkdir(parents=True)
    for name in ("sdd.md", "evidence.md", "receipt.json"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    def sha(name):
        return hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
    ledger = {"sdd_path": "sdd.md", "sdd_sha256": "old", "requirements": [
        {"id": "R-001", "verdict": "pass", "note": "Measured", "evidence": [
            {"path": "evidence.md", "sha256": "old"}],
         "receipts": [{"path": "receipt.json", "sha256": sha("receipt.json")}]},
        {"id": "R-002", "verdict": "fail", "note": "Failed", "evidence": [], "receipts": []},
    ]}
    (tmp_path / "docs/design/convergence.json").write_text(json.dumps(ledger), encoding="utf-8")
    result = refresh(tmp_path, "a" * 40)
    assert [r["verdict"] for r in result["requirements"]] == ["unresolved", "fail"]
    assert result["requirements"][0]["evidence"][0]["sha256"] == sha("evidence.md")
    (tmp_path / "receipt.json").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="Immutable"):
        refresh(tmp_path, "b" * 40)
