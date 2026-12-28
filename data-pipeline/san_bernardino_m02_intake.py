"""Bounded USGS OFR 00-193 acquisition and development-only M02 evidence."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import pyproj

REPO = Path(__file__).resolve().parents[1]
FILES = {
    "gravity.txt": ("https://pubs.usgs.gov/of/2000/0193/sb-gravity-of00-193.txt", 49815,
                    "1e518e8630f5fece6aeb6d79f163fa6b8cdc419c31e5ef3974eba2e724e1cb6a"),
    "metadata.xml": ("https://geo-nsdi.er.usgs.gov/metadata/open-file/00-193/metadata.xml", 16933,
                     "646fb343b2f1d98ac4a1939fcaeacfdeb02f7534fb964db79a50c29feaa0ac21"),
    "readme.txt": ("https://pubs.usgs.gov/of/2000/0193/readme.txt", 4656,
                   "4c08fa5a12c770511064fdfe06a6c43b6761cdc8290c926abe46e610ba7c2937"),
}
EXPOSED = frozenset((0, 1, 614))
BLOCK_M, BUFFER_M, SEED = 1000, 100, 104729


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def external(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve().is_relative_to(REPO):
        raise ValueError("Use an absolute path outside the repository")
    return path


def check(body, name):
    _, size, digest = FILES[name]
    if len(body) != size or sha(body) != digest:
        raise ValueError(f"Changed USGS source: {name}")
    return body


def acquire(directory):
    directory = external(directory)
    if directory.exists():
        raise ValueError("Acquisition destination must be new")
    bodies = {}
    for name, (url, size, _) in FILES.items():
        request = Request(url, headers={"User-Agent": "Geophysics-source-review/1.0"})
        with urlopen(request, timeout=30) as response:
            if urlsplit(response.geturl()).scheme != "https" or urlsplit(response.geturl()).hostname != urlsplit(url).hostname:
                raise ValueError(f"Unexpected redirect for {name}")
            bodies[name] = check(response.read(size + 1), name)
    directory.mkdir(parents=True, exist_ok=False)
    for name, body in bodies.items():
        with (directory / name).open("xb") as stream:
            stream.write(body)


def read_sources(directory):
    directory = external(directory)
    bodies = {}
    for name, (_, size, _) in FILES.items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
            raise ValueError(f"Invalid source file: {name}")
        bodies[name] = check(path.read_bytes(), name)
    lines = bodies["gravity.txt"].decode("ascii").splitlines()
    if len(lines) != 615 or any(len(line) != 80 for line in lines):
        raise ValueError("Unexpected gravity record layout")
    return lines


def integer(token):
    token = token.strip()
    if not token or not token.lstrip("+-").isdigit():
        raise ValueError("Invalid fixed-width integer")
    return int(token)


def geometry(line):
    station = line[:8].strip()
    lat_d, lat_m = integer(line[8:11]), integer(line[11:15])
    lon_d, lon_m = integer(line[15:19]), integer(line[19:23])
    if not station or not station.isalnum() or not (0 <= lat_m < 6000 and 0 <= lon_m < 6000):
        raise ValueError("Invalid station or degree-minute coordinate")
    lat, lon = lat_d + lat_m / 6000, -(lon_d + lon_m / 6000)
    if not (33 < lat < 35 and -119 < lon < -115):
        raise ValueError("Coordinate outside expected regional domain")
    return station, lon, lat


def make_plan(lines):
    """Use coordinates and identifiers only. Exclude exposed blocks and duplicate IDs."""
    project = pyproj.Transformer.from_crs(4267, 26711, always_xy=True, allow_ballpark=False)
    positions = []
    for i, line in enumerate(lines):
        station, lon, lat = geometry(line)
        x, y = project.transform(lon, lat, errcheck=True)
        if not all(map(math.isfinite, (x, y))):
            raise ValueError("Nonfinite projected coordinate")
        positions.append((station.casefold(), x, y, (math.floor(x / BLOCK_M), math.floor(y / BLOCK_M))))
    counts = Counter(p[0] for p in positions)
    exposed_blocks = {positions[i][3] for i in EXPOSED if i < len(positions)}
    eligible = [i for i, p in enumerate(positions) if counts[p[0]] == 1 and p[3] not in exposed_blocks]
    blocks = {positions[i][3] for i in eligible}
    if len(blocks) < 5:
        raise ValueError("Insufficient independent spatial blocks")
    ordered = sorted(blocks, key=lambda b: (sha(canonical([SEED, *b])), b))
    outer_blocks = set(ordered[:math.ceil(len(ordered) * 0.2)])
    outer = [i for i in eligible if positions[i][3] in outer_blocks]
    development, excluded = [], {}
    for i, (_, x, y, block) in enumerate(positions):
        if counts[positions[i][0]] > 1:
            excluded[str(i)] = "duplicate_station_id"
        elif block in exposed_blocks:
            excluded[str(i)] = "previously_inspected_block"
        elif block in outer_blocks:
            continue
        elif any((x - positions[j][1]) ** 2 + (y - positions[j][2]) ** 2 <= BUFFER_M ** 2 for j in outer):
            excluded[str(i)] = "outer_buffer"
        else:
            development.append(i)
    if not development or not outer:
        raise ValueError("Empty spatial partition")
    plan = dict(schema="geophysics.san-bernardino-m02-plan/v1", source_sha256=FILES["gravity.txt"][2],
                crs="EPSG:26711", block_m=BLOCK_M, buffer_m=BUFFER_M, seed=SEED,
                inspected_rows=sorted(EXPOSED), development_rows=development, outer_rows=outer,
                excluded=excluded, purpose="Prospective spatial partition; not independent acquisition validation")
    plan["plan_sha256"] = sha(canonical(plan))
    return plan


def report(lines, plan):
    expected = make_plan(lines)
    if canonical(plan) != canonical(expected):
        raise ValueError("Plan differs from geometry-only replay")
    records = []
    for i in expected["development_rows"]:
        line = lines[i]
        station, lon, lat = geometry(line)
        # Source uses implied decimals. Keep compact observed-gravity token opaque.
        elevation = integer(line[23:29]) / 10
        faa, sba, itc, tc, cba, iso = (integer(line[a:b]) / 100 for a, b in
                                      ((36, 46), (46, 53), (53, 58), (58, 62), (63, 70), (70, 76)))
        if tc < 0 or itc < 0 or not line[62].isalpha():
            raise ValueError(f"Invalid terrain correction at row {i}")
        records.append(dict(source_row=i, station=station, row_sha256=sha(line.encode("ascii")),
                            latitude_deg=lat, longitude_deg=lon, elevation_ft=elevation,
                            observed_gravity_compact_token=line[29:36],
                            faa_mgal=faa, sba_mgal=sba, inner_terrain_mgal=itc, terrain_mgal=tc,
                            terrain_code=line[62], cba_mgal=cba, isostatic_mgal=iso,
                            cba_minus_sba_minus_terrain_mgal=cba - sba - tc,
                            terrain_accuracy_scale_mgal=abs(tc) * 0.1, cba_sigma_mgal=None))
    return dict(schema="geophysics.san-bernardino-m02-intake/v1",
                source=dict(doi="10.3133/ofr00193", files={n: dict(url=v[0], bytes=v[1], sha256=v[2])
                            for n, v in FILES.items()}, horizontal="NAD27", vertical="1929 datum as described by USGS",
                            gravity_datum="IGSN71", normal_gravity="GRS67", reduction_density_g_cm3=2.67),
                implementation=dict(sha256=sha(Path(__file__).read_bytes()), pyproj=pyproj.__version__,
                                    proj=pyproj.proj_version_str),
                plan_sha256=expected["plan_sha256"], development_rows=records,
                eligibility=dict(modelling_eligible=False, outer_observations_parsed=False,
                    missing=["propagated CBA uncertainty or covariance", "reviewed fixed background",
                             "continuous surface and receiver geometry", "independent validation evidence"]),
                scope="Terrain 10% is a reported accuracy estimate, not a standard deviation or CBA uncertainty.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("acquire", "plan", "report"))
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "acquire":
            acquire(args.directory)
            return 0
        lines = read_sources(args.directory)
        if args.action == "plan":
            result, destination = make_plan(lines), args.output
        else:
            if not args.plan or args.plan.is_symlink() or args.plan.stat().st_size > 1000000:
                raise ValueError("A bounded external plan is required")
            plan = json.loads(external(args.plan).read_bytes())
            result, destination = report(lines, plan), args.output
        if not destination:
            raise ValueError("A new external output is required")
        with external(destination).open("xb") as stream:
            stream.write(canonical(result))
        print(json.dumps(dict(schema=result["schema"], plan_sha256=result["plan_sha256"],
                              development_rows=len(result["development_rows"]))))
        return 0
    except (OSError, ValueError, UnicodeError, pyproj.exceptions.ProjError) as error:
        print(f"San Bernardino intake failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
