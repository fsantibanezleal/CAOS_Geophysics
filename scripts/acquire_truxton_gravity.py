"""Acquire the two pinned USGS Truxton members into external local custody."""
import argparse
import hashlib
from pathlib import Path
import sys
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from truxton_gravity_screen import CSV_SHA, XML_SHA, pinned

BASE = "https://www.sciencebase.gov/catalog/file/get/5b156f66e4b092d9651e1e30?f="
MEMBERS = (
    ("Truxton_AdjustedGravity_tabular.csv", 20903, CSV_SHA,
     "__disk__e9%2F8b%2F24%2Fe98b2487e15af1bf508bc62c788e315033be1db8"),
    ("Truxton_AdjustedGravity_tabular.xml", 19150, XML_SHA,
     "__disk__ed%2F7e%2Fed%2Fed7eed801e9df257aa7465e9a1de507e97792f1e"),
)


def acquire(root, opener=urlopen):
    root = Path(root)
    if not root.is_absolute() or not root.is_dir():
        raise ValueError("An existing absolute external directory is required")
    for path in (root, *root.parents):
        if path.is_symlink() or (path / ".git").exists():
            raise ValueError("Use a nonredirected directory outside Git checkouts")
    for name, size, sha, query in MEMBERS:
        target = root / name
        if target.exists() or target.is_symlink():
            pinned(target, size, sha)
            continue
        with opener(BASE + query, timeout=60) as stream:
            raw = stream.read(size + 1)
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("Provider bytes differ from the pinned source")
        with target.open("xb") as output:
            output.write(raw)
        pinned(target, size, sha)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    try:
        acquire(args.directory)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Acquisition refused: {error}\n")
    print("Both original USGS members verified. Run screen_truxton_gravity.py to screen.")


if __name__ == "__main__":
    main()
