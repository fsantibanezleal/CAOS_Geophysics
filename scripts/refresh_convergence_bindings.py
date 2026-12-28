"""Refresh source hashes without promoting any scientific or release verdict."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

from check_sdd_convergence import checked_path, digest, strict_json

ROOT = Path(__file__).resolve().parents[1]


def refresh(root: Path, revision: str) -> dict:
    path = root / "docs/design/convergence.json"
    ledger = strict_json(path)
    ledger["sdd_sha256"] = digest(checked_path(root, ledger["sdd_path"]))
    ledger["assessed_revision"] = revision
    ledger["assessed_at"] = datetime.now(timezone.utc).isoformat()
    for requirement in ledger["requirements"]:
        changed = False
        for receipt in requirement.get("receipts", []):
            if digest(checked_path(root, receipt["path"])) != receipt["sha256"]:
                raise ValueError(f"Immutable measured receipt changed: {receipt['path']}")
        for evidence in requirement.get("evidence", []):
            actual = digest(checked_path(root, evidence["path"]))
            changed |= evidence["sha256"] != actual
            evidence["sha256"] = actual
        # Measured receipts are immutable evidence. A new source revision needs
        # fresh measured gates before a current-source pass can be asserted.
        if requirement["verdict"] == "pass":
            requirement["verdict"] = "unresolved"
            requirement["note"] = ("Previous pass remains historical; current-revision "
                                   "measurement is required. " + requirement["note"])
        elif changed:
            requirement["note"] += " Evidence bindings refreshed without changing the verdict."
    return ledger


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the refreshed ledger")
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    # Require committed evidence, so a revision cannot be attributed to dirty sources.
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True)
    if dirty:
        print("Commit tracked source changes before refreshing revision bindings.", file=sys.stderr)
        return 2
    result = refresh(ROOT, revision)
    if args.write:
        (ROOT / "docs/design/convergence.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        print("Bindings calculated; use --write to update the ledger.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
