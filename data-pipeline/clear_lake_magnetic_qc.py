"""Bounded local QC of the pinned Clear Lake author magnetic grid.

No coordinate transformation, levelling, height inference or inversion is performed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import sys

from potential_sources import canonical, publish_bytes, safe_target
from sources import SourceError, load_ledger, local_data_root

SOURCE_ID = "clear-lake-author-potentials-v2"
MEMBER = "data/aeromagnetic_data.csv"
HEADER = ["", "easting", "northing", "TFMA", "zone"]
MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 1_500_000
MAX_LINE = 4096
MAX_TILES = 4096
MAX_FLAG_EXAMPLES = 1000
TILE_WIDTH = 5000


def number(token: str, name: str) -> float | None:
    if token.strip() in {"", "NA", "N/A"}:
        return None
    try:
        value = float(token)
    except ValueError:
        raise SourceError(f"Invalid numeric token in {name}") from None
    return value if math.isfinite(value) else None


def scan(path: Path, record: dict) -> dict:
    """Verify the exact selected member while accumulating bounded tile statistics."""
    contract = record.get("archive_contract", {})
    pin = contract.get("selected_members", {}).get(MEMBER)
    if (record.get("source_id") != SOURCE_ID or record.get("rights_decision") != "mirror"
            or not record.get("rights_statement") or not record.get("citation")
            or not isinstance(pin, dict) or not isinstance(pin.get("bytes"), int)
            or not 0 < pin["bytes"] <= MAX_BYTES):
        raise SourceError("Clear Lake magnetic member lacks reviewed rights or bounded pin")
    if path.is_symlink() or not path.is_file() or path.stat().st_size != pin["bytes"]:
        raise SourceError("Magnetic member must be a regular file of the pinned size")
    digest = hashlib.sha256()
    tiles = {}
    flags = Counter()
    examples = []
    rows = valid = size = 0
    zones = Counter()
    with path.open("rb") as stream:
        def line():
            nonlocal size
            raw = stream.readline(MAX_LINE + 1)
            if len(raw) > MAX_LINE:
                raise SourceError("Magnetic CSV line exceeds bound")
            size += len(raw)
            if size > pin["bytes"]:
                raise SourceError("Magnetic CSV exceeds pinned bytes")
            digest.update(raw)
            return raw

        def fields(raw):
            try:
                return next(csv.reader([raw.decode("utf-8").rstrip("\r\n")], strict=True))
            except (UnicodeError, csv.Error, StopIteration) as error:
                raise SourceError("Invalid magnetic CSV record") from error

        if fields(line()) != HEADER:
            raise SourceError("Unexpected Clear Lake magnetic CSV header")
        while raw := line():
            rows += 1
            if rows > MAX_ROWS:
                raise SourceError("Magnetic CSV row limit exceeded")
            values = fields(raw)
            if len(values) != len(HEADER):
                raise SourceError(f"Magnetic CSV row {rows} has wrong column count")
            x, y, value, zone = (number(token, name) for token, name in zip(values[1:], HEADER[1:]))
            reasons = []
            if None in (x, y, value, zone):
                reasons.append("missing_or_nonfinite")
            if x is not None and not 100000 <= x <= 900000:
                reasons.append("easting_range")
            if y is not None and not 0 <= y <= 10000000:
                reasons.append("northing_range")
            if zone is not None and (not zone.is_integer() or not 1 <= zone <= 60):
                reasons.append("zone_range")
            if value is not None and abs(value) > 1e9:
                reasons.append("value_range")
            if reasons:
                flags.update(reasons)
                if len(examples) < MAX_FLAG_EXAMPLES:
                    examples.append({"data_row": rows, "reasons": reasons})
                continue
            valid += 1
            zones[str(int(zone))] += 1
            key = (int(zone), math.floor(x / TILE_WIDTH), math.floor(y / TILE_WIDTH))
            if key not in tiles:
                if len(tiles) >= MAX_TILES:
                    raise SourceError("Magnetic CSV tile limit exceeded")
                tiles[key] = [0, 0.0, value, value]
            entry = tiles[key]
            entry[0] += 1
            entry[1] += (value - entry[1]) / entry[0]
            entry[2] = min(entry[2], value)
            entry[3] = max(entry[3], value)
    if (size, digest.hexdigest()) != (pin["bytes"], pin.get("sha256")):
        raise SourceError("Magnetic member byte/hash mismatch; no derivative published")
    if not rows:
        raise SourceError("Empty magnetic CSV")
    return {
        "schema": "geophysics.clear-lake-magnetic-qc/v1",
        "source_id": SOURCE_ID, "member": MEMBER, "member_bytes": size,
        "member_sha256": digest.hexdigest(), "archive_sha256": record.get("sha256"),
        "citation": record["citation"], "rights_statement": record["rights_statement"],
        "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "parameters": {"tile_size_source_coordinate_units": TILE_WIDTH, "max_rows": MAX_ROWS,
                       "max_tiles": MAX_TILES, "flag_example_limit": MAX_FLAG_EXAMPLES},
        "rows": rows, "included_rows": valid, "flagged_rows": rows - valid,
        "flag_counts": dict(sorted(flags.items())), "flag_examples": examples,
        "flag_examples_truncated": rows - valid > len(examples), "zone_counts": dict(sorted(zones.items())),
        "tiles": [{"zone": z, "easting_bin": x, "northing_bin": y, "count": v[0],
                   "mean_TFMA": v[1], "min_TFMA": v[2], "max_TFMA": v[3]}
                  for (z, x, y), v in sorted(tiles.items())],
        "interpretation": {
            "quantity": "Source column TFMA; unit and full coordinate reference not independently established here",
            "lineage": "Author-compiled magnetic grid; not raw flight/tie observations",
            "uncertainty": "Unavailable; tile range is spatial variation, not measurement error",
            "modelling_eligible": False, "corrections_applied": False,
            "limits": "No inferred sensor height, datum transformation, inversion or field accuracy claim",
        },
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path)
    args = parser.parse_args(argv)
    try:
        root = local_data_root(args.data_root)
        record = load_ledger()[SOURCE_ID]
        relative = PurePosixPath("data/downloads/extracted") / SOURCE_ID / MEMBER
        result = scan(safe_target(root, relative, "downloads"), record)
        body = canonical(result)
        sha = hashlib.sha256(body).hexdigest()
        target = safe_target(root, PurePosixPath("data/raw/processed") / SOURCE_ID /
                             ("magnetic-qc-" + sha + ".json"), "raw")
        publish_bytes(target, body)
        print(json.dumps({"source_id": SOURCE_ID, "rows": result["rows"],
                          "flagged_rows": result["flagged_rows"], "output": str(target), "sha256": sha}))
    except (SourceError, OSError, ValueError, KeyError) as error:
        print(f"{SOURCE_ID}: magnetic QC failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
