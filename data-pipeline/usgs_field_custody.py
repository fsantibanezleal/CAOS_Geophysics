"""Verify the frozen USGS field view without inventing a subsurface truth model."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import json
import math
from pathlib import Path
from statistics import median

from usgs_absolute_gravity import digest, replay_acquisition

MANIFEST_SHA = "875903a3b1a19a7516078551dadd3d4595e4c16d78c8ee1dd531f4a226a1955c"
VIEW_SHA = "7fedf6e6f3074134d2785dadc87ab8c26939acdcb2be3b569931f0da297a75d2"
VIEW_KEYS = {"schema", "source", "service", "rights", "retrieved_utc", "analysis_sha256",
             "response_hashes", "records", "repeat", "limits"}


def audit_repeats(rows: list[dict], view: dict) -> dict:
    """Independently check group membership and differences against source microGal.

    Source decimals avoid subtracting nearly equal absolute gravities in binary
    floating point. The view stores mGal as float64, so allow 3e-10 mGal for
    subtraction roundoff at approximately 980,000 mGal.
    """
    if set(view) != VIEW_KEYS or view["schema"] != "usgs-sgp-view-1" or view["rights"] != "CC0-1.0":
        raise ValueError("unexpected field view schema or truth-bearing fields")
    groups = defaultdict(list)
    source_ids = set()
    for r in rows:
        ident = r["ObjectId"]
        if type(ident) is not int or ident in source_ids:
            raise ValueError("duplicate or invalid source measurement ID")
        source_ids.add(ident)
        key = (r["Station"], r["Latitude__NAD83_"], r["Longitude__NAD83_"],
               r["Elevation__m_NAVD88_"], r["Transfer_height__cm_"])
        when = datetime.fromisoformat(r["Date"] + "T" + r["Time__UTC_"] + "+00:00")
        gravity = Decimal(str(r["Gravity__microGal_"])) / 1000
        sigma = Decimal(str(r["Uncertainty__microGal_"])) / 1000
        if not gravity.is_finite() or not sigma.is_finite() or sigma <= 0:
            raise ValueError("invalid source gravity or uncertainty")
        groups[key].append((when, ident, gravity, sigma))
    records = view["records"]
    if len(records) != len(source_ids) or {r["id"] for r in records} != source_ids:
        raise ValueError("measurement inventory differs")
    expected = {k: sorted(v) for k, v in groups.items() if len(v) >= 2}
    seen = set()
    max_error = 0.0

    def compare(actual, reference):
        nonlocal max_error
        if not math.isfinite(actual):
            raise ValueError("nonfinite repeat value")
        error = abs(actual - float(reference))
        max_error = max(max_error, error)
        if error > 3e-10:
            raise ValueError("repeat value differs from source microGal")

    for r in view["repeat"]:
        key = (r["station"], r["latitude_nad83"], r["longitude_nad83"],
               r["elevation_navd88_m"], r["transfer_cm"])
        if key not in expected or key in seen:
            raise ValueError("unexpected or duplicate repeat group")
        seen.add(key)
        items = expected[key]
        if r["measurement_ids"] != [v[1] for v in items] or len(r["delta_from_first_mgal"]) != len(items):
            raise ValueError("repeat measurement identity or chronology differs")
        for delta, item in zip(r["delta_from_first_mgal"], items):
            compare(delta, item[2] - items[0][2])
        compare(r["range_mgal"], max(v[2] for v in items) - min(v[2] for v in items))
        compare(r["median_sigma_mgal"], median(v[3] for v in items))
    if seen != set(expected):
        raise ValueError("missing repeat groups")
    return {"measurements": len(records), "location_height_groups": len(groups),
            "repeated_groups": len(seen), "max_repeat_arithmetic_error_mgal": max_error}


def verify(source: Path, view_path: Path) -> dict:
    manifest_bytes = (source / "manifest.json").read_bytes()
    view_bytes = view_path.read_bytes()
    if digest(manifest_bytes) != MANIFEST_SHA or digest(view_bytes) != VIEW_SHA:
        raise ValueError("frozen field source or view hash differs")
    manifest, view = json.loads(manifest_bytes), json.loads(view_bytes)
    replayed = replay_acquisition(source, manifest)
    analysis_bytes = (source / "analysis.json").read_bytes()
    if digest(analysis_bytes) != manifest["analysis_sha256"] or json.loads(analysis_bytes) != replayed:
        raise ValueError("saved analysis differs from response replay")
    expected = {"schema": "usgs-sgp-view-1", "source": manifest["source"], "service": manifest["service"],
                "rights": manifest["rights"], "retrieved_utc": manifest["retrieved_utc"],
                "analysis_sha256": manifest["analysis_sha256"],
                "response_hashes": [{k: r[k] for k in ("name", "bytes", "sha256")} for r in manifest["responses"]],
                "records": replayed["records"], "repeat": replayed["repeat"], "limits": replayed["limits"]}
    if view != expected:
        raise ValueError("view differs from source replay")
    rows = []
    for entry in manifest["responses"][1:]:
        raw = (source / entry["name"]).read_bytes()
        if len(raw) != entry["bytes"] or digest(raw) != entry["sha256"]:
            raise ValueError("source response changed during audit")
        rows.extend(f["attributes"] for f in json.loads(raw)["features"])
    stats = audit_repeats(rows, view)
    return {"schema": "geophysics.field-custody-audit/v1", "status": "field-observation-replay-passed",
            "manifest_sha256": MANIFEST_SHA, "view_sha256": VIEW_SHA,
            "analysis_sha256": manifest["analysis_sha256"], **stats,
            "field_truth": None, "model_accuracy": None, "inversion_eligible": False,
            "scope": "repeat observations only; no geological truth or inversion acceptance"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--view", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.source, args.view), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
