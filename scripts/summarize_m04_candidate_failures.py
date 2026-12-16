"""Hash-check M04 matrix receipts and summarize sparse wall-cap diagnostics."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _summary_values(values: list[float]) -> dict:
    if not values:
        return {"count": 0, "median": None, "minimum": None, "maximum": None}
    return {
        "count": len(values),
        "median": statistics.median(values),
        "minimum": min(values),
        "maximum": max(values),
    }


def summarize_matrix(matrix_path: Path) -> dict:
    if (not matrix_path.is_absolute() or matrix_path.is_symlink()
            or not matrix_path.is_file()):
        raise ValueError("matrix must be an absolute regular non-symlink file")
    matrix_path = matrix_path.resolve()
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    if matrix.get("schema") != "magnetic-m04-candidate-matrix-1":
        raise ValueError(f"unsupported matrix schema: {matrix_path}")
    entries = matrix.get("cell_receipts")
    if type(entries) is not list or len(entries) != 24:
        raise ValueError("M04 candidate matrix must reference exactly 24 cell receipts")

    outcomes: Counter[str] = Counter()
    sparse_wall_caps = []
    verified_cells = 0
    for entry in entries:
        if type(entry) is not dict or set(entry) != {"path", "sha256"}:
            raise ValueError("invalid cell receipt manifest entry")
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("cell receipt path escapes its matrix directory")
        receipt_path = matrix_path.parent / relative
        if receipt_path.is_symlink() or not receipt_path.is_file():
            raise ValueError(f"cell receipt is missing or linked: {relative}")
        if _sha256(receipt_path) != entry["sha256"]:
            raise ValueError(f"cell receipt hash mismatch: {relative}")
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        row = receipt.get("row")
        candidates = row.get("candidates") if type(row) is dict else None
        if type(candidates) is not dict or set(candidates) != {"l2", "sparse"}:
            raise ValueError(f"unexpected candidate cell shape: {relative}")
        verified_cells += 1

        for method, candidate in candidates.items():
            fit = candidate.get("fit") or {}
            metric = candidate.get("metric") or {}
            status = fit.get("status") or metric.get("status") or "missing"
            reason = fit.get("reason") or metric.get("reason") or "none"
            outcomes[f"{method}:{status}:{reason}"] += 1
            if method != "sparse" or reason != "wall_cap":
                continue

            history = fit.get("history") or []
            certificate_seconds = []
            for state in history:
                for audit in state.get("terminal_audits") or []:
                    check = audit.get("check") if type(audit) is dict else None
                    seconds = check.get("seconds") if type(check) is dict else None
                    if type(seconds) in (int, float) and seconds >= 0:
                        certificate_seconds.append(float(seconds))
            stages = fit.get("stages") or []
            failed_stage = next((stage for stage in stages
                                 if stage.get("status") == "failed"), None)
            last_state = history[-1] if history else {}
            attempt = last_state.get("last_conditioning_attempt") or {}
            resource = attempt.get("resource") or {}
            sparse_wall_caps.append({
                "beta": row.get("beta"),
                "fold": row.get("fold"),
                "elapsed_seconds": fit.get("elapsed_seconds"),
                "history_states": len(history),
                "terminal_audit_count": len(certificate_seconds),
                "terminal_audit_seconds": sum(certificate_seconds),
                "completed_epsilon_stages": sum(
                    stage.get("status") == "converged" for stage in stages),
                "failed_epsilon": (None if failed_stage is None
                                   else failed_stage.get("epsilon_q")),
                "last_cg_iterations": attempt.get("iterations"),
                "last_prospective_bytes": resource.get("prospective_peak_bytes"),
            })

    elapsed = [float(row["elapsed_seconds"]) for row in sparse_wall_caps
               if type(row.get("elapsed_seconds")) in (int, float)]
    audit_time = [float(row["terminal_audit_seconds"]) for row in sparse_wall_caps]
    shares = [row["terminal_audit_seconds"] / row["elapsed_seconds"]
              for row in sparse_wall_caps if row.get("elapsed_seconds")]
    history_states = [float(row["history_states"]) for row in sparse_wall_caps]
    audit_counts = [float(row["terminal_audit_count"]) for row in sparse_wall_caps]
    stages = Counter(row["completed_epsilon_stages"] for row in sparse_wall_caps)
    peaks = [row["last_prospective_bytes"] for row in sparse_wall_caps
             if type(row.get("last_prospective_bytes")) is int]
    return {
        "matrix": str(matrix_path),
        "matrix_sha256": _sha256(matrix_path),
        "product_commit": (matrix.get("identity") or {}).get("product_commit"),
        "verified_cell_receipts": verified_cells,
        "outcomes": dict(sorted(outcomes.items())),
        "sparse_wall_cap_count": len(sparse_wall_caps),
        "wall_cap_elapsed_seconds": _summary_values(elapsed),
        "wall_cap_terminal_audit_seconds": _summary_values(audit_time),
        "wall_cap_terminal_audit_share": _summary_values(shares),
        "wall_cap_history_states": _summary_values(history_states),
        "wall_cap_terminal_audit_count": _summary_values(audit_counts),
        "wall_cap_completed_epsilon_stages": dict(sorted(stages.items())),
        "wall_cap_last_prospective_bytes": _summary_values([float(x) for x in peaks]),
        "wall_cap_cells": sparse_wall_caps,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", type=Path, action="append", required=True,
                        help="absolute matrix.json path; repeat for multiple immutable runs")
    args = parser.parse_args()
    try:
        result = [summarize_matrix(path) for path in args.matrix]
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, f"M04 receipt analysis failed: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
