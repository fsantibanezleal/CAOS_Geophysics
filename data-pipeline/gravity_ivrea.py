"""Audit the pinned CC BY Ivrea gravity station release without inferring datums."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import statistics

SHA = "bc7b962c3a177457606a7afcf9a64c5c0dd544dc467fee6ae0194dd9d44438be"
NAME = "Scarponi_et_al_2020_Gravity_Data.txt"


def audit(path: Path) -> dict:
    if path.name != NAME or path.stat().st_size != 16013:
        raise ValueError("Ivrea source size or filename differs")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Ivrea source hash differs")
    lines = raw.decode("utf-8-sig").splitlines()
    header = next(i for i, line in enumerate(lines) if line.split() ==
                  ["STATION", "LON", "LAT", "ELEV[m]", "GRAV[mGal]", "FA[mGal]", "BA[mGal]"])
    rows, ids = [], set()
    for line in lines[header+1:]:
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) != 8 or not all(re.fullmatch(r"[0-9]+", x) for x in fields[:2]):
            raise ValueError("invalid Ivrea station row")
        index, station = map(int, fields[:2])
        lon, lat, elevation, gravity, free_air, bouguer = map(float, fields[2:])
        if (rows and index <= rows[-1][0] or station in ids or not all(map(math.isfinite,
                (lon, lat, elevation, gravity, free_air, bouguer))) or not -180 <= lon <= 180
                or not -90 <= lat <= 90):
            raise ValueError("invalid Ivrea station identity or values")
        ids.add(station)
        rows.append([index, station, lon, lat, elevation, gravity, free_air, bouguer])
    if len(rows) != 206:
        raise ValueError("unexpected Ivrea station count")
    return dict(schema="gravity-ivrea-audit-1", source_sha256=SHA, doi="10.5281/zenodo.10075734",
                license="CC BY 4.0", attribution="Scarponi et al. (2020), New gravity data and 3-D density model constraints on the Ivrea Geophysical Body",
                reported_uncertainty_mgal=1, rows=rows, field_inversion_eligible=False,
                reasons=["height_datum_and_receiver_height_not_declared", "uncertainty_not_a_per_station_covariance",
                         "bouguer_anomaly_is_a_processed_quantity", "no_independent_density_truth"])


def slab_summary(rows, density=2670):
    """Descriptive comparison, using published elevation as a comparison height."""
    if not math.isfinite(density) or density <= 0:
        raise ValueError("positive finite comparison density required")
    coefficient = 2 * math.pi * 6.67430e-11 * 1e5
    differences = [r[6] - r[7] - coefficient * density * r[4] for r in rows]
    return dict(n=len(differences), density_kg_m3=density, minimum_mgal=min(differences),
                maximum_mgal=max(differences), mean_mgal=statistics.mean(differences),
                rms_mgal=math.sqrt(statistics.mean(v*v for v in differences)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.source)
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(result, output, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        output.write("\n")
