"""Verify a frozen exact-total L2 fit without consuming its outer holdout."""
import argparse
import json
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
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
    from magnetic_exact_freeze import verify_exact_freeze
    from magnetic_exact_certificate import certify
    raw = args.request.read_bytes()
    receipt = verify_exact_freeze(raw, args.matrix_dir, args.freeze)
    print(json.dumps({"freeze_sha256": receipt["receipt_sha256"],
                      "model_sha256": receipt["frozen_model_sha256"],
                      "certificate": certify(raw, receipt["fit"])}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
