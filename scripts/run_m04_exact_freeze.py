"""Freeze the selected exact-total model or consume its sealed outer evaluation."""
import argparse
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "evaluate", "verify"))
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--matrix-dir", required=True, type=Path)
    parser.add_argument("--freeze", required=True, type=Path)
    args = parser.parse_args()
    if args.request.is_symlink() or not args.request.is_file() or args.request.stat().st_size > 8_388_608:
        parser.error("bounded regular request required")
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
    import magnetic_exact_freeze as freeze
    from magnetic_exact_outer import evaluate_exact
    raw = args.request.read_bytes()
    if args.action == "freeze":
        result = freeze.freeze_exact(raw, args.matrix_dir, args.freeze)
    elif args.action == "evaluate":
        result = evaluate_exact(raw, args.matrix_dir, args.freeze)
    else:
        result = freeze.verify_exact_freeze(raw, args.matrix_dir, args.freeze)
    print(result["schema"], result["status"], result.get("receipt_sha256"))
    return 0 if result["status"] in ("converged", "complete") else 2


if __name__ == "__main__":
    raise SystemExit(main())
