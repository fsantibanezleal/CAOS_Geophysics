"""Generate independent native M01 correction receipts for browser parity tests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from gravity_processing import process_survey


def oracle():
    rows = []
    for i, (lat, height, surface) in enumerate([
        (0, 0, 0), (45, 1234, 1200), (-67.3, 10000, 4000),
        (90, 100000, 3000), (-89.999, 0.05, 0),
    ]):
        rows.append(dict(station_id=f"control-{i}", latitude_deg=lat, longitude_deg=i,
                         receiver_height_m=height, surface_height_m=surface,
                         original_value=980000 + i, value_mgal=980000 + i,
                         gravity_sigma=0.1, receiver_sigma_m=0.2,
                         surface_sigma_m=0.3, latitude_sigma_deg=0.001))
    dataset = dict(schema_version="gravity-stations-1", state="observed_absolute", history=[],
                   metadata=dict(source_kind="synthetic_control",
                                 source_sha256=sha256(b"browser parity controls").hexdigest(),
                                 source_citation="Authored parity controls", rights="Apache-2.0",
                                 crs="EPSG:4326", reference_ellipsoid="WGS84",
                                 height_datum="ellipsoidal", height_unit="m", height_sign="upward",
                                 gravity_unit="mGal", gravity_sign="downward",
                                 gravity_quantity="absolute_gravity", gravity_datum="WGS84",
                                 tide_system="tide_free", instrument_processing={
                                     k: dict(status="applied" if k == "calibration" else "not_applicable",
                                             citation="Synthetic control")
                                     for k in ("calibration", "drift", "tide")}),
                   stations=rows)
    cases = []
    for target in ("gravity_disturbance", "bouguer_disturbance"):
        for model in ("independent_first_order", "conservative_marginals"):
            result = process_survey(dataset, dict(target=target, uncertainty_model=model,
                                                 density_kg_m3=2670, density_sigma_kg_m3=20))
            cases.append(dict(target=target, model=model, values=result["qc"]["derived_mgal"],
                              sigma=result["processing"]["uncertainty_mgal"]))
    return dict(stations=rows, cases=cases, engine="gravity_processing.process_survey")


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
            raise SystemExit("Native correction oracle differs")
    else:
        parser.error("specify --write or --check")
