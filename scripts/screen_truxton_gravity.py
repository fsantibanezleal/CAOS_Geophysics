"""Screen pinned USGS Truxton station gravity and metadata without inversion."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from truxton_gravity_screen import screen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("metadata", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(screen(args.csv, args.metadata), allow_nan=False, indent=2))
    except (OSError, ValueError, KeyError, StopIteration) as error:
        parser.exit(1, f"Source screen refused: {error}\n")


if __name__ == "__main__":
    main()
