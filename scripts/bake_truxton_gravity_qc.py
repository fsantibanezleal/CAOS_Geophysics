"""Bake the reviewed CC0 Truxton station QC view from pinned source members."""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from truxton_gravity_qc import build, serialize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        body = serialize(build(args.source / "Truxton_AdjustedGravity_tabular.csv",
                               args.source / "Truxton_AdjustedGravity_tabular.xml"))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as stream:
            stream.write(body)
    except (ValueError, OSError) as error:
        parser.exit(2, f"Truxton bake failed: {error}\n")
    print(f"{len(body)} bytes SHA-256 {hashlib.sha256(body).hexdigest()}")


if __name__ == "__main__":
    main()
