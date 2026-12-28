"""Development-only, source-bound Kīlauea field evidence for M02.

Produces a review packet, never an inversion request. The original CSV and
metadata stay outside the repository. Outer observations remain unparsed.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import pyproj

import kilauea_gravity_candidate as source

METADATA_SHA256 = "f3368a3ce221c3b87d4198ff4045931bc32ab87599cfb0dc8a741edbbb0a903d"
METADATA_BYTES = 22154
FIELDS = ("Station", "Date", "UTC", "Latitude", "Longitude", "Easting", "Northing",
          "EllipsoidalHeight", "EllipsoidalHeightErr", "OrthometricElevation",
          "OrthometricElevationErr", "MeterGrav", "StdDev", "MDDriftCorr",
          "DDriftCorr", "LatCorr", "FACorr", "TerrCorr", "CBAGrav")
FORMULA_TOLERANCE = 0.00001  # arithmetic diagnostic, not measurement precision


def sha(body):
    return hashlib.sha256(body).hexdigest()


def metadata_identity(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != METADATA_BYTES:
        raise ValueError("Missing or changed USGS metadata size")
    body = path.read_bytes()
    if sha(body) != METADATA_SHA256:
        raise ValueError("Changed USGS metadata SHA-256")
    return dict(bytes=len(body), sha256=sha(body))


def report(csv_path, metadata_path, plan_path):
    """Verify source and frozen geometry plan before reading development values."""
    metadata = metadata_identity(metadata_path)
    rows = source.read_source(Path(csv_path))
    expected = source.split_geometry(rows)
    plan_path = Path(plan_path)
    if plan_path.is_symlink() or not plan_path.is_file() or plan_path.stat().st_size > 1_000_000:
        raise ValueError("Invalid external split plan")
    if plan_path.read_bytes() != source.canonical(expected):
        raise ValueError("Plan receipt differs from geometry-only replay")
    qc = source.development_qc(rows, expected)
    project = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32605", always_xy=True, allow_ballpark=False)
    records = []
    for index in expected["development_rows"]:
        row = rows[index]
        n = lambda key: source.number(row, key)
        lat, lon, x, y = (n(k) for k in ("Latitude", "Longitude", "Easting", "Northing"))
        if not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError("Invalid geographic coordinate")
        projected_x, projected_y = project.transform(lon, lat, errcheck=True)
        horizontal_difference = math.hypot(projected_x-x, projected_y-y)
        if not math.isfinite(horizontal_difference):
            raise ValueError("Nonfinite coordinate discrepancy")
        ellipsoid, orthometric = n("EllipsoidalHeight"), n("OrthometricElevation")
        relative_sd = n("StdDev")
        height_sd = [n("EllipsoidalHeightErr"), n("OrthometricElevationErr")]
        if min(relative_sd, *height_sd) <= 0:
            raise ValueError("Nonpositive reported dispersion or height error")
        calculated = n("MeterGrav") + n("MDDriftCorr") - n("DDriftCorr") - n("LatCorr") + n("FACorr") - n("TerrCorr")
        cba = n("CBAGrav")
        discrepancy = cba - calculated
        if not math.isfinite(discrepancy):
            raise ValueError("Nonfinite correction discrepancy")
        records.append(dict(source_row=index, station=row["Station"],
            original_fields={k: row[k] for k in FIELDS},
            original_row_sha256=source.digest(row),
            horizontal=dict(easting_m=x, northing_m=y, geographic_to_utm_difference_m=horizontal_difference),
            heights=dict(ellipsoidal_m=ellipsoid, orthometric_m=orthometric,
                         ellipsoid_minus_orthometric_m=ellipsoid-orthometric,
                         reported_ellipsoidal_error_m=height_sd[0], reported_orthometric_error_m=height_sd[1]),
            gravity=dict(published_cba_mgal=cba, reconstructed_cba_mgal=calculated,
                         published_minus_reconstructed_mgal=discrepancy,
                         formula_diagnostic_flag=abs(discrepancy) > FORMULA_TOLERANCE,
                         relative_reading_stddev_mgal=relative_sd, cba_sigma_mgal=None),
        ))
    differences = sorted(r["horizontal"]["geographic_to_utm_difference_m"] for r in records)
    return dict(schema="geophysics.kilauea-m02-field-intake/v1",
        source=dict(doi="10.5066/P1QQTADD", rights="CC0", csv_sha256=source.SHA256,
                    csv_bytes=source.SIZE, metadata=metadata, horizontal_reference="WGS84 / UTM zone 5N",
                    ellipsoidal_reference="WGS84", orthometric_reference="GEOID12B", gravity_unit="mGal"),
        implementation=dict(intake_sha256=sha(Path(__file__).read_bytes()),
                            split_source_sha256=sha(Path(source.__file__).read_bytes()),
                            pyproj_version=pyproj.__version__, proj_version=pyproj.proj_version_str),
        plan_sha256=expected["plan_sha256"], development_rows=records,
        diagnostics=dict(formula_tolerance_mgal=FORMULA_TOLERANCE,
            formula_flag_count=sum(r["gravity"]["formula_diagnostic_flag"] for r in records),
            max_formula_discrepancy_mgal=qc["max_cba_formula_discrepancy_mgal"],
            max_horizontal_discrepancy_m=differences[-1]),
        eligibility=dict(modelling_eligible=False, outer_observations_parsed=False,
            missing=["propagated CBA uncertainty or reviewed covariance",
                     "resolved correction-lineage discrepancies", "fixed gravity background and reference",
                     "reviewed continuous surface and receiver-to-surface geometry",
                     "independent holdout and alternative-model evidence"]),
        scope="Development-only evidence. Reported reading dispersion and height errors are not CBA uncertainty.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "metadata", "plan"):
        parser.add_argument("--"+name, required=True, type=Path)
    parser.add_argument("--output", type=Path, help="New external evidence JSON")
    args = parser.parse_args()
    try:
        if args.output and (not args.output.is_absolute() or args.output.resolve().is_relative_to(source.REPO)):
            raise ValueError("Output must be an absolute path outside the repository")
        result = report(args.source, args.metadata, args.plan)
        if args.output:
            with args.output.open("xb") as stream:
                stream.write(source.canonical(result))
        print(json.dumps(dict(plan_sha256=result["plan_sha256"], development_rows=len(result["development_rows"]),
                              diagnostics=result["diagnostics"], eligibility=result["eligibility"]), allow_nan=False))
    except (OSError, ValueError, UnicodeError, pyproj.exceptions.ProjError) as error:
        print(f"Kīlauea field intake failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
