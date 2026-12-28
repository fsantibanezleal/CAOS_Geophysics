"""IGRF-14 geodetic synthesis using the pinned IAGA coefficient table."""
import hashlib
import math
from pathlib import Path

COEFFICIENT_SHA256 = '8f8d88403028fc4ee92c4f38d97b46e0a87e2cfc496045b43c9e26c1d6b0903c'
_PATH = Path(__file__).resolve().parents[1] / 'frontend/src/data/igrf14coeffs.txt'


def load_coefficients():
    body = _PATH.read_bytes()
    if hashlib.sha256(body).hexdigest() != COEFFICIENT_SHA256:
        raise ValueError('IGRF-14 coefficient identity mismatch')
    terms = []
    for line in body.decode('ascii').splitlines():
        if line.startswith(('g ', 'h ')):
            kind, n, m, *values = line.split()
            terms.append((kind, int(n), int(m), tuple(map(float, values))))
    if len(terms) != 195 or any(len(v) != 27 for _, _, _, v in terms):
        raise ValueError('Invalid IGRF-14 coefficient table')
    return tuple(terms)


_TERMS = load_coefficients()


def igrf14(latitude, longitude, height_km, year):
    """WGS84 geodetic degrees, ellipsoidal km and decimal year to N/E/down nT."""
    if (not all(map(math.isfinite, (latitude, longitude, height_km, year))) or
            abs(latitude) > 90 or abs(longitude) > 180 or
            not -1 <= height_km <= 600 or not 1900 <= year <= 2030):
        raise ValueError('Unsupported IGRF-14 coordinates, height or year')
    lat, lon = map(math.radians, (latitude, longitude))
    a, f = 6378.137, 1 / 298.257223563
    e2 = f*(2-f)
    s, c = math.sin(lat), math.cos(lat)
    normal = a / math.sqrt(1-e2*s*s)
    rho, z = (normal+height_km)*c, (normal*(1-e2)+height_km)*s
    radius = math.hypot(rho, z)
    gc = math.atan2(z, rho)
    theta, delta = math.pi/2-gc, lat-gc
    ct, st = math.cos(theta), math.sin(theta)
    p, d = ([[0.0]*14 for _ in range(14)] for _ in range(2))
    p[0][0], p[1][0], p[1][1] = 1, ct, st
    d[1][0], d[1][1] = -st, ct
    for n in range(2, 14):
        q = math.sqrt(1-1/(2*n))
        p[n][n] = q*st*p[n-1][n-1]
        d[n][n] = q*(ct*p[n-1][n-1]+st*d[n-1][n-1])
        for m in range(n):
            b, den = math.sqrt((n-1+m)*(n-1-m)), math.sqrt((n+m)*(n-m))
            p[n][m] = ((2*n-1)*ct*p[n-1][m]-b*(p[n-2][m] if m<n-1 else 0))/den
            d[n][m] = ((2*n-1)*(ct*d[n-1][m]-st*p[n-1][m])-b*(d[n-2][m] if m<n-1 else 0))/den
    epoch = min(25, int((year-1900)//5))
    fraction = (year-(1900+5*epoch))/5
    g, h = ([[0.0]*14 for _ in range(14)] for _ in range(2))
    for kind, n, m, values in _TERMS:
        value = (values[25]+(year-2025)*values[26] if epoch == 25 else
                 values[epoch]+fraction*(values[epoch+1]-values[epoch]))
        (g if kind == 'g' else h)[n][m] = value
    north = east = down = 0.0
    for n in range(1, 14):
        radial = (6371.2/radius)**(n+2)
        for m in range(n+1):
            cm, sm = math.cos(m*lon), math.sin(m*lon)
            v = g[n][m]*cm+h[n][m]*sm
            north += radial*v*d[n][m]
            down -= radial*(n+1)*v*p[n][m]
            ratio = p[n][m]/st if abs(st)>1e-10 else (d[n][m]*ct if m == 1 else 0)
            east += radial*m*(g[n][m]*sm-h[n][m]*cm)*ratio
    north_g = north*math.cos(delta)+down*math.sin(delta)
    down_g = down*math.cos(delta)-north*math.sin(delta)
    horizontal = math.hypot(north_g, east)
    return dict(north_nt=north_g, east_nt=east, down_nt=down_g, horizontal_nt=horizontal,
                total_nt=math.hypot(horizontal, down_g),
                declination_deg=math.degrees(math.atan2(east, north_g)),
                inclination_deg=math.degrees(math.atan2(down_g, horizontal)))
