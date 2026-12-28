"""Read-only audit of locally acquired ledger objects and their existing receipts.

No network requests, downloads, receipt creation or rights inference occur.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from sources import SourceError, _inside, _raw_key, _receipt, _verify, load_ledger, local_data_root  # noqa: E402
from pathlib import PurePosixPath
from datetime import datetime


def audit(root):
    root = local_data_root(root)
    rows = []
    for source_id, record in load_ledger().items():
        row = {"source_id": source_id, "rights": record["rights_decision"]}
        rows.append(row)
        if record["acquisition"] in {"generated", "provider-link"}:
            row["state"] = record["acquisition"]
            continue
        try:
            raw = _inside(root, _raw_key(record["raw_path"]), "downloads")
            receipt = _inside(root, PurePosixPath("data/raw/acquisition") / (source_id + ".json"), "raw")
            if not raw.is_file() or not receipt.is_file():
                row["state"] = "missing-local-object-or-receipt"
                continue
            _verify(raw, record)
            proof = json.loads(receipt.read_text(encoding="utf-8"))
            expected = _receipt(record, raw, root, "existing-verified", raw.name)
            fields = ("schema", "asset_id", "owner_scope", "source_id", "object_url", "mime",
                      "detected_format", "bytes", "sha256", "storage_key", "rights_decision",
                      "rights_statement", "citation", "validation_status")
            if any(proof.get(field) != expected[field] for field in fields):
                raise SourceError(f"{source_id}: receipt identity differs")
            if (proof.get("acquisition_method") not in {"provider-fetch", "local-import", "existing-verified"}
                    or not isinstance(proof.get("original_filename"), str)
                    or not proof["original_filename"].strip()
                    or Path(proof["original_filename"]).name != proof["original_filename"]
                    or datetime.fromisoformat(proof["retrieved_at_utc"]).utcoffset() is None):
                raise SourceError(f"{source_id}: receipt provenance invalid")
            row.update(state="verified-local", bytes=raw.stat().st_size,
                       sha256=proof["sha256"],
                       receipt_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest())
        except (OSError, SourceError, ValueError, KeyError, TypeError) as exc:
            row.update(state="invalid", reason=str(exc))
    return {"schema": "geophysics.local-source-custody/v1", "sources": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.data_root)
    print(json.dumps(report, indent=2))
    return int(any(row["state"] in {"invalid", "missing-local-object-or-receipt"} for row in report["sources"]))


if __name__ == "__main__":
    raise SystemExit(main())
