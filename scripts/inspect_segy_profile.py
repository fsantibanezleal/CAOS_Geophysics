"""Inspect a bounded SEG-Y rev1 profile without modifying the source."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from segy_profile_qc import inspect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--sha256", required=True)
    for name in ("sources", "receivers", "interval-us", "samples", "coordinate-scalar"):
        parser.add_argument("--" + name, required=True, type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if len(args.sha256) != 64 or any(c not in "0123456789abcdef" for c in args.sha256):
            raise ValueError("Invalid SHA-256")
        result = inspect(args.input, sha256=args.sha256, source_count=args.sources,
                         receiver_count=args.receivers, interval_us=args.interval_us,
                         samples=args.samples, coordinate_scalar=args.coordinate_scalar)
        raw = (json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n").encode()
        with args.output.open("xb") as stream:
            stream.write(raw)
    except (OSError, ValueError, OverflowError):
        parser.exit(1, "SEG-Y inspection refused; check source, declarations and fresh output.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
