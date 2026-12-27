"""Run or resume the exact-total M04 development matrix."""
import argparse
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--wall-seconds", type=float, default=120.)
    args = parser.parse_args()
    if args.request.is_symlink() or not args.request.is_file() or args.request.stat().st_size > 8_388_608:
        parser.error("bounded regular request file required")
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
    from magnetic_exact_matrix import run_exact_matrix
    result = run_exact_matrix(args.request.read_bytes(), args.output_dir, wall_seconds=args.wall_seconds)
    print("selected:", result["selected"])
    return 0 if result["selected"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
