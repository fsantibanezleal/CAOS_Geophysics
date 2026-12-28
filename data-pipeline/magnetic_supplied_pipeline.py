"""Source-bound local M03 supplied-survey workflow."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path

from pyproj import CRS

import magnetic_processing as m03
from magnetic_reference_correction import correct_reference_csv
from magnetic_tie_leveling import level_magnetic_ties, leveled_samples

MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 5000
MAX_GRID = 50_000
MAX_PAIRS = 300_000
FIELDS = ("easting", "northing", "value", "line_id", "line_role", "sensor_height_m", "sample_order")
MODES = ("levelled_anomaly", "prelevel_anomaly", "aligned_raw_total")
MAPPING = {k: k for k in FIELDS}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def exact(obj, keys, label):
    if not isinstance(obj, dict) or set(obj) != set(keys.split()):
        raise ValueError(f"{label}: expected exactly {keys}")


def nonempty(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise ValueError(f"{label}: nonempty bounded text required")


def number(value, label, minimum=0):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        raise ValueError(f"{label}: finite value >= {minimum} required")
    return float(value)


def validate(config, body):
    exact(config, "schema source mode mapping settings reference_correction tie_leveling upstream", "config")
    if config["schema"] != "magnetic-supplied-pipeline-config-1" or config["mode"] not in MODES:
        raise ValueError("Unsupported schema or processing mode")
    if type(body) is not bytes or not 0 < len(body) <= MAX_BYTES:
        raise ValueError("Source must contain 1 byte to 16 MiB")
    source = config["source"]
    exact(source, "id sha256 citation rights kind processing_evidence height_reference height_kind height_evidence crs", "source")
    for key in ("id", "citation", "processing_evidence", "height_reference", "height_evidence", "crs"):
        nonempty(source[key], key)
    if source["sha256"] != sha(body):
        raise ValueError("Source SHA-256 differs from the declared pin")
    if source["rights"] not in ("local_processing", "redistribution_allowed"):
        raise ValueError("Explicit permission for local processing is required")
    if source["kind"] not in ("field_declared", "authored_synthetic"):
        raise ValueError("Declare field or synthetic source")
    if source["height_kind"] not in ("common_datum_elevation", "terrain_clearance", "other_declared"):
        raise ValueError("Declare the physical height kind")
    crs = CRS.from_user_input(source["crs"])
    if not crs.is_projected or len(crs.axis_info) < 2 or any(
            abs(a.unit_conversion_factor - 1) > 1e-12 for a in crs.axis_info[:2]):
        raise ValueError("A projected metre CRS is required")
    exact(config["settings"], "grid_spacing_m holdout_fraction seed", "settings")
    spacing = number(config["settings"]["grid_spacing_m"], "grid spacing", 0.001)
    fraction = number(config["settings"]["holdout_fraction"], "holdout fraction", 0.05)
    if spacing > 100000 or fraction > 0.5:
        raise ValueError("Settings exceed M03 bounds")
    nonempty(config["settings"]["seed"], "seed")
    if len(config["settings"]["seed"]) > 128:
        raise ValueError("Seed exceeds 128 characters")
    upstream = config["upstream"]
    if not isinstance(upstream, list) or len(upstream) > 8:
        raise ValueError("At most eight upstream provenance declarations")
    for item in upstream:
        exact(item, "sha256 citation transformation", "upstream")
        if not isinstance(item["sha256"], str) or len(item["sha256"]) != 64 or any(
                c not in "0123456789abcdef" for c in item["sha256"]):
            raise ValueError("Invalid upstream SHA-256")
        nonempty(item["citation"], "upstream citation")
        nonempty(item["transformation"], "upstream transformation")
    mode = config["mode"]
    reference = config["reference_correction"]
    if mode == "aligned_raw_total":
        if config["mapping"] is not None:
            raise ValueError("Raw correction requires canonical correction columns")
        exact(reference, "citation independent_channel_errors aligned_channels", "reference correction")
        nonempty(reference["citation"], "reference citation")
        if reference["independent_channel_errors"] is not True or reference["aligned_channels"] is not True:
            raise ValueError("Aligned channels and independent errors must be explicitly declared")
    else:
        if reference is not None:
            raise ValueError("Reference correction is forbidden for processed anomalies")
        if not isinstance(config["mapping"], dict) or set(config["mapping"]) != set(FIELDS):
            raise ValueError("Explicit mapping of all seven survey fields required")
        for name in config["mapping"].values():
            nonempty(name, "column")
        if len(set(config["mapping"].values())) != len(FIELDS):
            raise ValueError("Mapped columns must be distinct")
    leveling = config["tie_leveling"]
    if leveling is not None:
        if mode == "levelled_anomaly":
            raise ValueError("Provider-levelled anomalies cannot be levelled again")
        exact(leveling, "heldout_tie_ids max_height_difference_m max_segment_length_m reference_evidence common_vertical_datum fixed_reference_ties", "tie leveling")
        if (source["height_kind"] != "common_datum_elevation" or leveling["common_vertical_datum"] is not True
                or leveling["fixed_reference_ties"] is not True):
            raise ValueError("Leveling requires common-datum sensor elevations and fixed reference ties")
        ids = leveling["heldout_tie_ids"]
        if not isinstance(ids, list) or not ids or len(ids) > MAX_ROWS:
            raise ValueError("Declare held-out tie IDs")
        for line in ids:
            nonempty(line, "tie ID")
        if len(set(ids)) != len(ids):
            raise ValueError("Repeated held-out tie ID")
        number(leveling["max_height_difference_m"], "height tolerance")
        number(leveling["max_segment_length_m"], "segment length", 0.001)
        nonempty(leveling["reference_evidence"], "common datum and fixed tie evidence")


def mapped_rows(body, mapping):
    reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig", "strict"), newline=""), strict=True)
    names = reader.fieldnames
    if not names or len(set(names)) != len(names) or not set(mapping.values()) <= set(names):
        raise ValueError("Missing or duplicate CSV headers")
    rows = []
    for row in reader:
        if len(rows) >= MAX_ROWS or None in row or any(v is None for v in row.values()):
            raise ValueError("CSV row count or shape exceeds bounds")
        rows.append({key: row[column] for key, column in mapping.items()})
    return rows


def request_for(rows, source, config, digest, state):
    return {"schema": "magnetic-flightline-process-request-1",
            "source": {"source_id": source["id"], "sha256": digest, "citation": source["citation"],
                       "rights_decision": source["rights"], "processing_state": state,
                       "value_unit": "nT", "value_quantity": "total-field anomaly",
                       "sensor_height_reference": source["height_reference"]},
            "frame": {"crs": source["crs"], "coordinates_are_projected": True, "linear_unit": "m"},
            "mapping": MAPPING, "settings": config["settings"], "rows": rows}


def check_geometry(request, leveling):
    _, settings, points = m03._parse_request(request)
    xs, ys = [p.easting_m for p in points], [p.northing_m for p in points]
    spacing = settings["grid_spacing_m"]
    cells = (math.floor((max(xs) - min(xs)) / spacing) + 1) * (math.floor((max(ys) - min(ys)) / spacing) + 1)
    if cells > MAX_GRID:
        raise ValueError("Supplied survey exceeds 50,000 grid cells")
    lines = {}
    for p in points:
        lines.setdefault((p.line_role, p.line_id), []).append(p)
    if len({p.line_id for p in points}) != len(lines):
        raise ValueError("Line IDs cannot be shared between flight and tie roles")
    segments = {role: sum(len(v) - 1 for (r, _), v in lines.items() if r == role) for role in ("flight", "tie")}
    if segments["flight"] * segments["tie"] > MAX_PAIRS:
        raise ValueError("Potential flight/tie segment pairs exceed the bounded workflow")
    if leveling:
        for line in lines.values():
            ordered = sorted(line, key=lambda p: p.sample_order)
            if any(math.hypot(a.easting_m-b.easting_m, a.northing_m-b.northing_m)
                   > leveling["max_segment_length_m"] for a, b in zip(ordered, ordered[1:])):
                raise ValueError("A line segment exceeds the declared leveling interpolation limit")


def run(body, config):
    validate(config, body)
    source = config["source"]
    correction = None
    if config["mode"] == "aligned_raw_total":
        reference = config["reference_correction"]
        correction = correct_reference_csv(body, independent=True, reference=reference["citation"])
        if len(correction["rows"]) > MAX_ROWS:
            raise ValueError("Raw source exceeds 5,000 rows")
        rows = [{"easting": r["easting"], "northing": r["northing"], "value": r["anomaly_nt"],
                 "line_id": r["line_id"], "line_role": r["line_role"],
                 "sensor_height_m": r["sensor_height_m"], "sample_order": r["sample_order"]}
                for r in correction["rows"]]
    else:
        rows = mapped_rows(body, config["mapping"])
    if not 12 <= len(rows) <= MAX_ROWS:
        raise ValueError("Expected 12 to 5,000 survey rows")
    rows_hash = sha(encoded(rows))
    request = request_for(rows, source, config, rows_hash, config["mode"] + "; derived rows")
    leveling = config["tie_leveling"]
    check_geometry(request, leveling)
    result = m03.process(request, source_hash_verified=True)
    fit = None
    if leveling is not None:
        samples = result["survey_samples"]
        flights = sorted({s["line_id"] for s in samples if s["role"] == "flight"})
        fit = level_magnetic_ties(result["geometry_qc"]["crossover_interpolation_qc"]["crossings"],
                                  flights, leveling["heldout_tie_ids"], leveling["max_height_difference_m"])
        adjusted = leveled_samples(samples, fit)
        rows = [{"easting": s["easting_m"], "northing": s["northing_m"], "value": s["value"],
                 "line_id": s["line_id"], "line_role": s["role"], "sensor_height_m": s["sensor_height_m"],
                 "sample_order": s["sample_order"]} for s in adjusted]
        derived_hash = sha(encoded(rows))
        fit["parent_rows_sha256"] = rows_hash
        fit["output_rows_sha256"] = derived_hash
        request = request_for(rows, source, config, derived_hash, "constant flight offsets from training ties")
        result = m03.process(request, source_hash_verified=True)
    return {"schema": "magnetic-supplied-pipeline-result-1", "input_sha256": sha(body),
            "config_sha256": sha(encoded(config)), "config": config,
            "initial_rows_sha256": rows_hash, "reference_correction": correction,
            "tie_leveling": fit, "processing": result,
            "eligibility": {"source_bytes_verified": True, "external_source_evidence_verified": False,
                            "field_accuracy_accepted": False, "scientific_release_accepted": False},
            "limitations": ["Source rights, processing and height evidence are caller declarations.",
                            "Height agreement does not prove equal magnetic field at crossings.",
                            "Grid is interpolated at recorded heights; no inversion or continuation.",
                            "Held-out flight values after leveling may use training ties for their offsets."]}


def read_bounded(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Input must be a regular non-symlink file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if not 0 < len(raw) <= limit:
        raise ValueError("File exceeds its byte bound or is empty")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        config = m03._strict_json(read_bounded(args.config, 65536))
        result = run(read_bounded(args.csv, MAX_BYTES), config)
        payload = encoded(result)
        if len(payload) > 64 * 1024 * 1024:
            raise ValueError("Result exceeds 64 MiB")
        m03._write_new_file(args.output, payload)
    except (OSError, ValueError, UnicodeError, csv.Error) as error:
        parser.exit(2, f"Supplied M03 workflow failed: {error}\n")
    print(json.dumps({"bytes": len(payload), "sha256": sha(payload)}))


if __name__ == "__main__":
    main()
