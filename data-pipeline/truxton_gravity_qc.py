"""Build a public, source-bound Truxton station QC view."""
import csv
import io
import json
import math
from pyproj import Transformer

import truxton_gravity_screen as source

ATTRIBUTION = "Kennedy, J.R. and Wildermuth, L.M., 2020, Gravity data from the Truxton area, northwestern Arizona, USGS"
FGDC_CITATION = "Kennedy, Jeffrey R. and Kahler, Libby M., 2020, Gravity data from the Truxton area, northwestern Arizona, tabular format"
DOI = "https://doi.org/10.5066/P9ONSNAH"
RIGHTS_URL = "https://www.usgs.gov/data/gravity-data-truxton-area-northwestern-arizona"
A = 6378137.0
F = 1 / 298.257222101  # GRS80


def ecef(lat, lon, height):
    phi, lam = math.radians(lat), math.radians(lon)
    e2 = F * (2 - F)
    radius = A / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    return ((radius + height) * math.cos(phi) * math.cos(lam),
            (radius + height) * math.cos(phi) * math.sin(lam),
            (radius * (1 - e2) + height) * math.sin(phi))


def enu(lat, lon, height, origin):
    lat0, lon0, h0 = origin
    phi, lam = math.radians(lat0), math.radians(lon0)
    x, y, z = (a - b for a, b in zip(ecef(lat, lon, height), ecef(lat0, lon0, h0)))
    return (-math.sin(lam)*x + math.cos(lam)*y,
            -math.sin(phi)*math.cos(lam)*x - math.sin(phi)*math.sin(lam)*y + math.cos(phi)*z,
            math.cos(phi)*math.cos(lam)*x + math.cos(phi)*math.sin(lam)*y + math.sin(phi)*z)


def build(csv_path, xml_path):
    # The screen verifies both original byte pins, metadata semantics and row validity.
    screen = source.screen(csv_path, xml_path)
    raw = source.pinned(csv_path, 20903, source.CSV_SHA)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    rows = [r for r in reader if any(r.values())]
    origin = tuple(sum(float(r[k]) for r in rows) / len(rows) for k in
                   ("Latitude(Degrees NAD83)", "Longitude(Degrees NAD83)", "Ellipsoid Height(m)"))
    stations, discrepancies = [], []
    projection = Transformer.from_crs(6318, 6341, always_xy=True)
    for index, r in enumerate(rows):
        v = {k: float(r[k]) for k in source.FIELDS[1:]}
        lat, lon, h = (v[k] for k in ("Latitude(Degrees NAD83)", "Longitude(Degrees NAD83)", "Ellipsoid Height(m)"))
        g, fac, theoretical, a, b, local, regional, cba = (v[k] for k in (
            "g(mGal)", "FreeAir_Corr(mG)", "Gravity_Theor(mG)", "Bullard_A(mG)",
            "Bullard_B(mG)", "LocalTC(mGal)", "RegionalTC(mGal)", "CBA(mGal)"))
        east, north, up = enu(lat, lon, h, origin)
        projected_e, projected_n = projection.transform(lon, lat, errcheck=True)
        delta = math.hypot(projected_e - v["Easting(m NAD83 UTM12N)"],
                           projected_n - v["Northing(m NAD83 UTM12N)"])
        discrepancies.append(delta)
        stations.append({"station": r["Station"], "source_index": index, "cba_mgal": cba,
                         "station_gravity_sd_mgal": v["SD(mGal)"], "latitude_deg": lat, "longitude_deg": lon,
                         "utm_e_m": v["Easting(m NAD83 UTM12N)"], "utm_n_m": v["Northing(m NAD83 UTM12N)"],
                         "ellipsoid_height_m": h, "navd88_height_m": v["Elevation(m NAVD88 GEOID12B)"],
                         "enu_e_m": round(east, 4), "enu_n_m": round(north, 4), "enu_u_m": round(up, 4),
                         "coordinate_check_delta_m": round(delta, 4),
                         "cba_closure_mgal": round(g - fac - theoretical - a - b + local + regional - cba, 6)})
    return {"schema": "geophysics.truxton-gravity-qc/v1",
            "source": {"id": "USGS P9ONSNAH", "doi": DOI, "attribution": ATTRIBUTION,
                       "fgdc_citation": FGDC_CITATION, "rights": "CC0 1.0", "rights_url": RIGHTS_URL,
                       "csv_sha256": source.CSV_SHA, "xml_sha256": source.XML_SHA},
            "frame": {"horizontal": "NAD83(2011), epoch 2010.00, UTM zone 12N",
                      "ellipsoid": "GRS80", "orthometric": "NAVD88 GEOID12B",
                      "enu_origin_lat_lon_ellipsoid_m": list(origin),
                      "enu_basis": "GRS80 geodetic to ECEF, rotated at mean latitude, longitude and ellipsoid height"},
            "coordinate_check": {"from_epsg": 6318, "to_epsg": 6341,
                                 "mean_difference_m": sum(discrepancies) / len(discrepancies),
                                 "max_difference_m": max(discrepancies),
                                 "interpretation": "Projection of rounded geographic coordinates versus published UTM; not independent survey accuracy."},
            "screen": screen, "stations": stations,
            "limits": ["Station gravity SD is not CBA uncertainty.",
                       "No network covariance or propagated correction uncertainty is supplied.",
                       "ENU up uses ellipsoidal heights; NAVD88 elevations remain separate.",
                       "QC only. No inversion, geological truth or field admission."]}


def serialize(view):
    return (json.dumps(view, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
