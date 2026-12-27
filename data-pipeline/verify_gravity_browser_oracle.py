"""Generate or check the browser normal-gravity oracle using pinned Boule."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path

import boule


def oracle():
    if version("boule") != "0.5.0":
        raise RuntimeError("Boule 0.5.0 is required")
    latitudes = [-90, -89.999, -67.3, -45, -0.001, 0, 23.4, 45, 66.5, 89.999, 90]
    heights = [0, 0.1, 1, 1234, 4000, 10000, 50000, 100000]
    return {
        "engine": "boule==0.5.0",
        "unit": "mGal",
        "reference": "WGS84.normal_gravity",
        "values": [[lat, h, float(boule.WGS84.normal_gravity(lat, h))]
                   for lat in latitudes for h in heights],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", type=Path)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    expected = oracle()
    if args.write:
        with args.write.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(expected, stream, indent=2, allow_nan=False)
            stream.write("\n")
    elif args.check:
        if json.loads(args.check.read_text(encoding="utf-8")) != expected:
            raise SystemExit("Boule oracle differs")
    else:
        parser.error("specify --write or --check")
