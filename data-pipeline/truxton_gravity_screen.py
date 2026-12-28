"""Source-bound screening of USGS Truxton adjusted gravity, never field admission."""
import csv
import hashlib
import io
import math
from pathlib import Path
import xml.etree.ElementTree as ET

CSV_SHA = "fc0e69d40ace42806259d28a2af2a643f92d5d337e598c2d286ba63bb16eadaa"
XML_SHA = "4c891947a8134ea1fa18da7edb6ae05fbeffafc03f3d2a6620ba6b12c045ab45"
FIELDS = ("Station", "g(mGal)", "SD(mGal)", "Latitude(Degrees NAD83)", "Longitude(Degrees NAD83)",
          "Ellipsoid Height(m)", "Northing(m NAD83 UTM12N)", "Easting(m NAD83 UTM12N)",
          "Elevation(m NAVD88 GEOID12B)", "FreeAir_Corr(mG)", "Gravity_Theor(mG)",
          "Bullard_A(mG)", "Bullard_B(mG)", "LocalTC(mGal)", "RegionalTC(mGal)", "CBA(mGal)")


def pinned(path, size, sha):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        raise ValueError("Source size or file type mismatch")
    with path.open("rb") as stream:
        raw = stream.read(size + 1)
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("Source digest mismatch")
    return raw


def screen(csv_path, xml_path):
    raw = pinned(csv_path, 20903, CSV_SHA)
    xml = pinned(xml_path, 19150, XML_SHA)
    # The pinned metadata identifies SD as station gravity, not CBA uncertainty.
    root = ET.fromstring(xml)
    definitions = {a.findtext("attrlabl"): a.findtext("attrdef") for a in root.findall(".//attr")}
    if not definitions.get("SD(mGal)", "").startswith("Standard deviation of station gravity"):
        raise ValueError("Unexpected uncertainty definition")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if tuple(next(reader)) != FIELDS:
        raise ValueError("Unexpected columns")
    ids, residuals, sd = set(), [], []
    trailing = 0
    for row in reader:
        if all(not cell for cell in row):
            trailing += 1
            continue
        if trailing or len(row) != len(FIELDS) or not row[0] or row[0] in ids:
            raise ValueError("Malformed or duplicate station")
        ids.add(row[0])
        v = [float(cell) for cell in row[1:]]
        if not all(math.isfinite(x) for x in v) or v[1] <= 0:
            raise ValueError("Invalid physical values")
        g, sigma, lat, lon, _, _, _, _, fac, theoretical, a, b, local, regional, cba = v
        if not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError("Invalid geographic coordinates")
        residuals.append(g - fac - theoretical - a - b + local + regional - cba)
        sd.append(sigma)
    if not residuals:
        raise ValueError("No stations")
    return {"schema": "geophysics.truxton-field-screen/v1", "source": "USGS P9ONSNAH",
            "rights": "CC0", "csv_sha256": CSV_SHA, "metadata_sha256": XML_SHA,
            "stations": len(ids), "empty_trailing_records": trailing,
            "station_gravity_sd_mgal_range": [min(sd), max(sd)],
            "max_cba_formula_rounding_difference_mgal": max(map(abs, residuals)),
            "horizontal_reference": "NAD83(2011) epoch 2010 UTM12N",
            "vertical_references": ["GRS80 ellipsoid", "NAVD88 GEOID12B"],
            "model_eligible": False,
            "unresolved": ["CBA propagated uncertainty and network covariance not supplied",
                           "vertical reference transformation and uncertainty not independently verified",
                           "spatially correlated correction errors not quantified"],
            "inversion_performed": False, "truth": None}
