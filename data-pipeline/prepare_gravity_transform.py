"""Prepare a native M01 transform request from verified corrections and explicit metric geometry."""
import argparse
import csv
import io
import json
import math
from pathlib import Path

from gravity_transforms import admit


def prepare(correction, geometry_csv, declarations, config):
    if set(declarations) != {"metric_crs", "mapping_citation", "source_free_citation", "geometry_error_citation"}:
        raise ValueError("Declare metric CRS, mapping, source-free region and geometry-error references")
    if any(not isinstance(v, str) or not v.strip() for v in declarations.values()):
        raise ValueError("Geometry declarations must be nonempty")
    reader = csv.DictReader(io.StringIO(geometry_csv, newline=""), strict=True)
    fields = {"station_id", "easting_m", "northing_m", "mask", "mask_reason"}
    if not reader.fieldnames or len(reader.fieldnames) != len(fields) or set(reader.fieldnames) != fields:
        raise ValueError("Geometry CSV requires station_id,easting_m,northing_m,mask,mask_reason")
    rows = {}
    for row in reader:
        if len(rows) >= 400 or None in row or any(v is None for v in row.values()):
            raise ValueError("Invalid geometry row or station count")
        sid = row["station_id"].strip()
        if not sid or sid in rows or row["mask"] not in ("true", "false"):
            raise ValueError("Duplicate station or invalid mask")
        xy = [float(row[key]) for key in ("easting_m", "northing_m")]
        if not all(map(math.isfinite, xy)):
            raise ValueError("Nonfinite metric coordinate")
        masked, reason = row["mask"] == "true", row["mask_reason"].strip()
        if masked != bool(reason):
            raise ValueError("Every masked station needs a reason; retained stations must have none")
        rows[sid] = (*xy, masked, reason or None)
    ids = [r["station_id"] for r in correction["dataset"]["stations"]]
    if set(ids) != set(rows):
        raise ValueError("Geometry must identify exactly the corrected stations")
    geometry = dict(station_ids=ids, easting_m=[rows[i][0] for i in ids],
                    northing_m=[rows[i][1] for i in ids],
                    upward_m=correction["qc"]["receiver_ellipsoidal_m"],
                    coordinate_unit="m", axis_order="easting,northing,upward",
                    vertical_reference="WGS84_ellipsoid", component="g_z_downward", data_unit="mGal",
                    geometry_error_model="fixed_geometry_conditional",
                    mask=[rows[i][2] for i in ids], mask_reasons=[rows[i][3] for i in ids], **declarations)
    request = dict(schema_version="gravity-transform-request-1", correction_result=correction,
                   geometry=geometry, config=config)
    admit(request)
    return request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("correction", "geometry", "declarations", "config", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not args.output.is_absolute() or any((p / ".git").exists() for p in output.parents):
        parser.error("Output must be an absolute new file outside Git repositories")
    def read(path):
        with path.open("rb") as stream:
            data = stream.read(32*1024*1024 + 1)
        if len(data) > 32*1024*1024:
            raise ValueError("Input exceeds 32 MiB")
        return data.decode("utf-8-sig")
    request = prepare(json.loads(read(args.correction)), read(args.geometry),
                      json.loads(read(args.declarations)), json.loads(read(args.config)))
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(request, stream, allow_nan=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
