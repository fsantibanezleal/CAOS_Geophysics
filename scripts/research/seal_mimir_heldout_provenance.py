"""Attach the exact product runner revision to a completed external MIMIR run.

This is used only for a run whose live process started before the runner began
writing provenance into its manifest. It modifies the exact completed
external manifest and never touches scientific outputs.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from scripts.research.analyze_mimir_heldout import BENCHMARKS, SEEDS


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _split_source_sha256(source: bytes) -> str:
    text = source.decode("utf-8")
    tree = ast.parse(text)
    function = next((node for node in tree.body
                     if isinstance(node, ast.FunctionDef)
                     and node.name == "source_group_partitions"), None)
    if function is None:
        raise ValueError("runner source has no source_group_partitions function")
    code = ast.get_source_segment(text, function)
    if code is None:
        raise ValueError("could not isolate source_group_partitions implementation")
    return sha256_bytes(code.encode("utf-8"))


def seal(run_root: Path, repo_root: Path, product_commit: str, kind: str = "neural") -> Path:
    repo_root = repo_root.resolve()
    run_root = run_root.resolve()
    if run_root == repo_root or repo_root in run_root.parents:
        raise ValueError("the external research run must remain outside the product checkout")
    if not re.fullmatch(r"[0-9a-f]{40}", product_commit):
        raise ValueError("product commit must be a full 40-character lowercase Git object ID")
    manifest_path = run_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing_seal = manifest.get("provenance_seal")
    if existing_seal and existing_seal.get("product_commit") != product_commit:
        raise ValueError("manifest was sealed to a different product commit")
    if manifest.get("mimir_commit") != "c7fb9c6a5839662ad2dd4a60869dec2dd74927a0":
        raise ValueError("unexpected pinned MIMIR commit")
    if tuple(manifest.get("benchmarks", ())) != BENCHMARKS or tuple(manifest.get("seeds", ())) != SEEDS:
        raise ValueError("manifest is not the complete declared 15-run matrix")
    results = run_root / "results.csv"
    if not results.is_file() or sha256_bytes(results.read_bytes()) != manifest.get("results_sha256"):
        raise ValueError("results.csv is absent or does not match its recorded SHA-256")
    expected = {(case, seed) for case in BENCHMARKS for seed in SEEDS}
    observed = set()
    result_name = "heldout_metrics.json" if kind == "neural" else "metrics.json"
    for path in run_root.glob(f"*/seed_*/{result_name}"):
        row = json.loads(path.read_text(encoding="utf-8"))
        observed.add((str(row["benchmark"]), int(row["seed"])))
        if kind == "neural":
            if not (path.with_name("best.pt").is_file() and path.with_name("training.log").is_file()):
                raise ValueError(f"checkpoint or training log is missing for {path.parent}")
            if sha256_bytes(path.with_name("best.pt").read_bytes()) != row.get("checkpoint_sha256"):
                raise ValueError(f"checkpoint hash mismatch for {path.parent}")
            if sha256_bytes(path.with_name("training.log").read_bytes()) != row.get("training_log_sha256"):
                raise ValueError(f"training-log hash mismatch for {path.parent}")
    if observed != expected:
        raise ValueError(f"matrix incomplete: missing={sorted(expected-observed)}, extra={sorted(observed-expected)}")
    runner_name = "run_mimir_heldout.py" if kind == "neural" else "run_mimir_classical_heldout.py"
    runner_blob = subprocess.run(
        ["git", "-C", str(repo_root), "show", f"{product_commit}:scripts/research/{runner_name}"],
        check=True, capture_output=True,
    ).stdout
    if not runner_blob:
        raise ValueError("the declared product commit has no held-out runner")
    runner_hash = sha256_bytes(runner_blob)
    split_blob = subprocess.run(
        ["git", "-C", str(repo_root), "show", f"{product_commit}:scripts/research/run_mimir_heldout.py"],
        check=True, capture_output=True,
    ).stdout
    split_hash = _split_source_sha256(split_blob)
    manifest["product_commit"] = product_commit
    manifest["runner_sha256"] = runner_hash
    manifest["split_algorithm_sha256"] = split_hash
    manifest["provenance_seal"] = {
        "run_id_start_utc": run_root.name.removeprefix("mimir-heldout-").removeprefix("mimir-classical-heldout-"),
        "product_commit": product_commit,
        "runner_git_blob_sha256": runner_hash,
        "split_algorithm_sha256": split_hash,
        "sealed_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "verify launch-time runner and canonical split-function provenance for an external run",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--product-commit", required=True)
    parser.add_argument("--kind", choices=("neural", "classical"), default="neural")
    args = parser.parse_args(argv)
    print(seal(args.run_root, args.repo_root, args.product_commit, args.kind))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
