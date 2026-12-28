"""Bounded USGS Krause Springs ERT1 inventory and metadata consistency audit.

Reads the original release ZIP without extracting files. It does not invert data
or reinterpret apparent resistivity as resistance or GPS precision as noise.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

ARCHIVE_BYTES = 6144588
ARCHIVE_SHA256 = "3530f72157f7170a6f7f48b34f34af27a6518648c55998cb078df3b1e67c4827"
MEMBERS = {
    "Res2dinv_Input_Files.zip": (112631, "896df2eec45908cc19203db0e85baa49375bf7d6ad4bac2ae1d54fb63139a411"),
    "Electrical_Restivity_Tomography_Data.csv": (14162, "32a9fdabdebebb1dd44719f6f1fb39db33318c5bcac5b25773e6b3cca113a5c2"),
    "GPS_Data.csv": (32247, "b54d3c3ff6db7c37eb27f0e30973133b822028b72da32a4f82006efdca3e66aa"),
}
PROFILE = "ERT1_RES2DINV_Input.Dat"
PROFILE_SHA256 = "d18e8617c1d2a38a0cae3908c3bfb9b775d4475aae2bd5c9e2295e2e8261ecb8"


def checked_member(archive: zipfile.ZipFile, name: str, size: int, digest: str) -> bytes:
    matches = [i for i in archive.infolist() if i.filename == name]
    if len(matches) != 1 or matches[0].file_size != size or matches[0].flag_bits & 1:
        raise ValueError(f"Unexpected archive member: {name}")
    with archive.open(matches[0]) as f:
        data = f.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Member identity mismatch: {name}")
    return data


def parse_ert1(data: bytes) -> tuple[list[tuple], list[tuple]]:
    """Read the pinned ERT1 Res2DInv general-array layout, preserving row order."""
    if len(data) > 217413:
        raise ValueError("Profile exceeds ERT1 byte bound")
    lines = data.decode("ascii").splitlines()
    if (len(lines) != 3543 or lines[0].strip() != "KrauseSpringsERT1_2m_84e_rs.bin"
            or [s.strip() for s in lines[1:9]] != ["2.00", "11", "0",
                "Type of measurement (0=app. resistivity,1=resistance)", "1", "3442", "2", "0"]
            or lines[3451:3454] != ["Topography in separate list", "2", "84"]
            or lines[3538:] != ["1", "0", "0", "0", "0"]):
        raise ValueError("Unexpected ERT1 header or trailer")
    rows = []
    for line in lines[9:3451]:
        fields = tuple(map(float, line.split()))
        if len(fields) != 10 or not all(map(math.isfinite, fields)) or fields[0] != 4 or fields[-1] == 0:
            raise ValueError("Invalid ERT1 measurement")
        electrodes = tuple(fields[j] for j in (1, 3, 5, 7))
        if len(set(electrodes)) != 4 or any(fields[j] != 0 for j in (2, 4, 6, 8)):
            raise ValueError("Unexpected ERT1 electrode layout")
        rows.append((*electrodes, fields[-1]))
    topo = [tuple(map(float, line.split(","))) for line in lines[3454:3538]]
    if (any(len(p) != 2 or not all(map(math.isfinite, p)) for p in topo)
            or [p[0] for p in topo] != list(range(0, 168, 2))):
        raise ValueError("Invalid ERT1 topography or electrode reference")
    positions = {p[0] for p in topo}
    if any(x not in positions for r in rows for x in r[:4]):
        raise ValueError("Invalid ERT1 electrode reference")
    return rows, topo


def reciprocal_count(rows: list[tuple]) -> int:
    """Count unordered pair exchanges, ignoring polarity, once per geometry."""
    keys = {(tuple(sorted(r[:2])), tuple(sorted(r[2:4]))) for r in rows}
    return sum(a < b and (b, a) in keys for a, b in keys)


def audit(path: Path) -> dict:
    with path.open("rb") as f:
        raw = f.read(ARCHIVE_BYTES + 1)
    if len(raw) != ARCHIVE_BYTES or hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Krause release identity mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members = {name: checked_member(z, name, *pin) for name, pin in MEMBERS.items()}
    with zipfile.ZipFile(io.BytesIO(members["Res2dinv_Input_Files.zip"])) as z:
        profile = checked_member(z, PROFILE, 217413, PROFILE_SHA256)
    rows, topo = parse_ert1(profile)
    def records(name):
        return list(csv.DictReader(io.StringIO(members[name].decode("utf-8-sig"), newline=None)))
    geometry = [r for r in records("Electrical_Restivity_Tomography_Data.csv") if r["ERT_Profile_ID"] == "ERT1"]
    gps = [r for r in records("GPS_Data.csv") if r["Survey_ID"] == "ERT" and r["Profile_ID"] == "1"]
    if len(geometry) != 84 or len(gps) != 84:
        raise ValueError("Unexpected ERT1 electrode inventory")
    geometry = {int(r["ERT_Electrode"]): r for r in geometry}
    gps = {int(r["Electrode_Location"]): r for r in gps}
    if set(geometry) != set(range(1, 85)) or set(gps) != set(geometry):
        raise ValueError("Duplicate or missing ERT1 electrode")
    differences = []
    for i in range(1, 85):
        a, b = geometry[i], gps[i]
        if (float(a["X_Coordinate_meters"]) != topo[i-1][0]
                or any(a[k] != b[k] for k in ("Latitude_decimal_degrees", "Longitude_decimal_degrees"))):
            raise ValueError("ERT1 electrode join mismatch")
        d = float(b["Elevation_meters_NAVD88"]) - float(a["Elevation_meters_NAVD88"])
        if not math.isfinite(d):
            raise ValueError("Nonfinite elevation")
        differences.append(d)
    return {
        "schema": "geophysics.krause-ert1-inventory/v1", "source_sha256": ARCHIVE_SHA256,
        "profile_sha256": PROFILE_SHA256, "profile": "ERT1", "measurement_count": len(rows),
        "electrode_count": len(topo), "quantity": "apparent resistivity as declared by input header",
        "negative_values": sum(r[-1] < 0 for r in rows), "reciprocal_geometry_pairs": reciprocal_count(rows),
        "gps_elevation_disagreements": sum(abs(d) > 0.1 for d in differences),
        "gps_minus_profile_elevation_range": [min(differences), max(differences)],
        "elevation_comparison": "both CSV columns labelled metres NAVD88; units unresolved, no conversion applied",
        "measurement_uncertainty": "not supplied in profile; GPS precision is not electrical uncertainty",
        "inversion_eligible": False, "scientific_acceptance": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="original USGS release ZIP")
    args = parser.parse_args()
    print(json.dumps(audit(args.archive), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
