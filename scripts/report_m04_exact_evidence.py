"""Summarize verified exact-total evidence without rescoring sealed observations."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--matrix-dir", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    args = parser.parse_args()
    if args.request.is_symlink() or not args.request.is_file() or args.request.stat().st_size > 8_388_608:
        parser.error("bounded regular request required")
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
    from magnetic_exact_freeze import verify_matrix, verify_exact_freeze
    from magnetic_exact_outer import verify_exact_outer
    from magnetic_exact_certificate import certify

    raw = args.request.read_bytes()
    matrix, selected, _ = verify_matrix(raw, args.matrix_dir)
    frozen = verify_exact_freeze(raw, args.matrix_dir, args.freeze)
    outer = verify_exact_outer(raw, args.matrix_dir, args.freeze)
    terminal = certify(raw, frozen["fit"])
    reasons = Counter(f"{fold['status']}:{fold['reason'] or 'none'}"
                      for candidate in matrix["candidates"] for fold in candidate["folds"])
    report = {"schema": "magnetic-exact-evidence-summary-1",
              "request_sha256": hashlib.sha256(raw).hexdigest(),
              "matrix_sha256": hashlib.sha256((args.matrix_dir / "matrix.json").read_bytes()).hexdigest(),
              "freeze_sha256": frozen["receipt_sha256"], "outer_sha256": outer["receipt_sha256"],
              "selected": selected["id"], "candidate_count": len(matrix["candidates"]),
              "complete_candidates": sum(c["status"] == "complete" for c in matrix["candidates"]),
              "fold_outcomes": dict(sorted(reasons.items())), "terminal": terminal,
              "metrics": outer["metrics"], "method_accepted": False,
              "field_validation": False, "online_admitted": False}
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
