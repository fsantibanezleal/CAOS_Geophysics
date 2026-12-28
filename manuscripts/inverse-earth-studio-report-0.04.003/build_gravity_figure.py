"""Rebuild the report's M01 vector figure from the frozen synthetic result."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
RESULT = ROOT / "data/derived/m01-scientific-course/prism-case-0/result.json"
SHA256 = "c3c94f316b60ec4badb7184d89181c514d66660939d3c75cf99d6a5e67e4f9b8"
sys.path.insert(0, str(ROOT / "data-pipeline"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    raw = RESULT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise SystemExit("Frozen M01 result hash mismatch")
    from gravity_transform_figures import render_diagnostics

    with tempfile.TemporaryDirectory(dir=args.scratch) as scratch:
        render_diagnostics(json.loads(raw), Path(scratch), report_pdf=True)
        shutil.copyfile(Path(scratch) / "m01-height-continuation.pdf", args.output)


if __name__ == "__main__":
    main()
