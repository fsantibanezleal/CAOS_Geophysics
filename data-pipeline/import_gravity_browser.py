"""Verify a browser correction export against its original CSV and replay native M01."""
import argparse
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path

from gravity_processing import process_survey

COLUMNS = ("station_id", "latitude_deg", "longitude_deg", "receiver_height_m", "surface_height_m",
           "gravity_mgal", "gravity_sigma_mgal", "receiver_sigma_m", "surface_sigma_m", "latitude_sigma_deg")


def replay(source: bytes, bundle: dict) -> dict:
    if len(source) > 8 * 1024 * 1024 or bundle.get("schema") != "gravity-browser-corrections-1":
        raise ValueError("Unsupported browser bundle or source size")
    if bundle.get("hash") != sha256(source).hexdigest():
        raise ValueError("Original CSV SHA-256 does not match browser export")
    citation = bundle.get("citation")
    if not isinstance(citation, str) or not citation.strip():
        raise ValueError("Source citation and rights required")
    kind, instrument, instrument_citation = bundle.get("kind"), bundle.get("instrument"), bundle.get("instrumentCitation")
    if kind not in ("field", "synthetic_control") or not isinstance(instrument, dict) or set(instrument) != {"calibration", "drift", "tide"}:
        raise ValueError("Explicit source kind and instrument processing required")
    if instrument["calibration"] != "applied" or any(v not in ("applied", "not_applicable") for v in instrument.values()) or not isinstance(instrument_citation, str) or not instrument_citation.strip():
        raise ValueError("Instrument processing status and reference required")
    options = bundle["options"]
    target, model = options["target"], options["uncertainty"]
    datum = options.get("heightDatum", "ellipsoidal")
    terrain = target == "terrain_adjusted_disturbance"
    if target not in ("gravity_disturbance", "bouguer_disturbance", "terrain_adjusted_disturbance") or model not in ("independent", "conservative") or datum not in ("ellipsoidal", "orthometric"):
        raise ValueError("Unsupported correction options")
    if terrain and model != "conservative":
        raise ValueError("Terrain requires conservative uncertainty")
    columns = set(COLUMNS) | ({"geoid_m", "geoid_sigma_m"} if datum == "orthometric" else set()) | ({"terrain_residual_mgal", "terrain_sigma_mgal"} if terrain else set())
    reader = csv.DictReader(io.StringIO(source.decode("utf-8-sig"), newline=""), strict=True)
    if not reader.fieldnames or len(reader.fieldnames) != len(columns) or set(reader.fieldnames) != columns:
        raise ValueError("CSV columns do not match the browser contract")
    stations = []
    for row in reader:
        if len(stations) >= 10000 or None in row or any(v is None for v in row.values()):
            raise ValueError("Invalid CSV row count or shape")
        def num(key):
            value = float(row[key].strip())
            if not math.isfinite(value):
                raise ValueError("Nonfinite CSV value")
            return value
        gravity = num("gravity_mgal")
        stations.append(dict(station_id=row["station_id"].strip(), latitude_deg=num("latitude_deg"),
                             longitude_deg=num("longitude_deg"), receiver_height_m=num("receiver_height_m"),
                             surface_height_m=num("surface_height_m"), original_value=gravity, value_mgal=gravity,
                             gravity_sigma=num("gravity_sigma_mgal"), receiver_sigma_m=num("receiver_sigma_m"),
                             surface_sigma_m=num("surface_sigma_m"), latitude_sigma_deg=num("latitude_sigma_deg")))
        if datum == "orthometric":
            stations[-1].update(geoid_m=num("geoid_m"), geoid_sigma_m=num("geoid_sigma_m"))
        if terrain:
            stations[-1].update(terrain_residual_mgal=num("terrain_residual_mgal"), terrain_sigma_mgal=num("terrain_sigma_mgal"))
    dataset = dict(schema_version="gravity-stations-1", state="observed_absolute", history=[],
                   metadata=dict(source_kind=kind, source_sha256=sha256(source).hexdigest(),
                                 source_citation=citation, rights=citation, crs="EPSG:4326",
                                 reference_ellipsoid="WGS84", height_datum=datum, height_unit="m",
                                 height_sign="upward", gravity_unit="mGal", gravity_sign="downward",
                                 gravity_quantity="absolute_gravity", gravity_datum="WGS84",
                                 tide_system="tide_free", instrument_processing={
                                     key: dict(status=instrument[key], citation=instrument_citation)
                                     for key in ("calibration", "drift", "tide")}), stations=stations)
    if datum == "orthometric":
        dataset["metadata"]["geoid_model"] = options.get("geoidModel")
    config = dict(target=target, uncertainty_model={
        "independent": "independent_first_order", "conservative": "conservative_marginals"}[model],
        density_kg_m3=options["density"], density_sigma_kg_m3=options["densitySigma"])
    if terrain:
        reference = options.get("terrain") or {}
        config["terrain"] = dict(kind="additive_residual_to_plate", unit="mGal", height_reference="WGS84_ellipsoid",
                                 density_kg_m3=reference.get("density"), source_sha256=reference.get("sourceSha256"),
                                 method=reference.get("method"), station_ids=[r["station_id"] for r in stations],
                                 additions_mgal=[r.pop("terrain_residual_mgal") for r in stations],
                                 sigma_mgal=[r.pop("terrain_sigma_mgal") for r in stations])
    result = process_survey(dataset, config)
    exported = bundle.get("rows")
    if not isinstance(exported, list) or len(exported) != len(stations):
        raise ValueError("Browser result station count differs")
    for i, (row, native) in enumerate(zip(exported, stations, strict=True)):
        if row.get("id") != native["station_id"]:
            raise ValueError("Browser result station identity differs")
        for name, expected in (("value", result["qc"]["derived_mgal"][i]),
                               ("sigma", result["processing"]["uncertainty_mgal"][i])):
            value = row.get(name)
            if type(value) not in (int, float) or not math.isfinite(value) or abs(value-expected) > 2e-5:
                raise ValueError(f"Browser/native {name} mismatch at station {i+1}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New JSON file outside the repository")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    if not args.output.is_absolute() or output.is_relative_to(root) or any((p / ".git").exists() for p in output.parents):
        parser.error("Output must be an absolute path outside Git repositories")
    if args.source.stat().st_size > 8*1024*1024 or args.bundle.stat().st_size > 32*1024*1024:
        parser.error("Input exceeds browser lane limits")
    result = replay(args.source.read_bytes(), json.loads(args.bundle.read_text(encoding="utf-8")))
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
