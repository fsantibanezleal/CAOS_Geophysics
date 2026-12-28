"""Verify a browser M01 handoff and execute the canonical native transform.

The original CSV is supplied separately. The handoff carries metric geometry,
its declarations and explicit transform settings. No coordinates are inferred.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from import_gravity_browser import replay
from prepare_gravity_transform import prepare
from gravity_transforms import export_bundle, transform_survey


def run(source: bytes, handoff: dict, output: Path) -> dict:
    if not isinstance(handoff, dict) or handoff.get("schema") != "gravity-browser-transform-1":
        raise ValueError("Unsupported browser transform handoff")
    geometry = handoff.get("geometry")
    if not isinstance(geometry, str) or len(geometry.encode("utf-8")) > 1024*1024:
        raise ValueError("Geometry CSV missing or exceeds 1 MiB")
    if sha256(geometry.encode("utf-8")).hexdigest() != handoff.get("geometrySha256"):
        raise ValueError("Geometry CSV SHA-256 mismatch")
    correction = replay(source, handoff["correction"])
    request = prepare(correction, geometry, handoff["declarations"], handoff["config"])
    result = transform_survey(request)
    receipt = export_bundle(request, result, output)
    return {**receipt, "selection_status": result["selection"]["status"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Original gravity CSV")
    parser.add_argument("--handoff", required=True, type=Path, help="Browser transform handoff JSON")
    parser.add_argument("--output-dir", required=True, type=Path, help="New absolute directory outside Git repositories")
    args = parser.parse_args()
    def bounded(path, limit):
        with path.open("rb") as stream:
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Input exceeds size limit")
        return data
    try:
        handoff = json.loads(bounded(args.handoff, 32*1024*1024).decode("utf-8-sig"))
        receipt = run(bounded(args.source, 8*1024*1024), handoff, args.output_dir)
        print(json.dumps({"result_sha256": receipt["result_sha256"], "selection_status": receipt["selection_status"],
                          "full_method_accepted": False}))
        return 0 if receipt["selection_status"] == "passed" else 3
    except (ValueError, TypeError, KeyError, OSError) as error:
        print(f"M01 browser transform rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
