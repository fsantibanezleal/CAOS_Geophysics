"""Bounded SEG-Y rev1 big-endian fixed-length trace QC, with explicit geometry."""
import hashlib
import math
from pathlib import Path
import struct

MAX_BYTES = 200 * 1024 * 1024
MAX_TRACES = 100000
FORMATS = {2: (4, "i"), 3: (2, "h"), 5: (4, "f"), 8: (1, "b")}


def inspect(path, *, sha256, source_count, receiver_count, interval_us, samples, coordinate_scalar):
    """Read the declared fixed-length subset; retain trace identities, not raw samples."""
    if any(type(v) is not int or v <= 0 for v in (source_count, receiver_count, interval_us, samples)):
        raise ValueError("Invalid declared dimensions")
    if type(coordinate_scalar) is not int or coordinate_scalar == 0 or abs(coordinate_scalar) > 32767:
        raise ValueError("Explicit nonzero coordinate scalar required")
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 3600 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("Invalid bounded SEG-Y file")
    digest = hashlib.sha256()
    records = []
    with path.open("rb") as stream:
        header = stream.read(3600)
        digest.update(header)
        u16 = lambda buf, offset: struct.unpack_from(">H", buf, offset)[0]
        revision, fixed, extended = u16(header, 3500), u16(header, 3502), u16(header, 3504)
        if revision != 0x100 or fixed != 1 or extended != 0:
            raise ValueError("Only rev1 fixed-length traces without extended headers are supported")
        if u16(header, 3254) != 1:
            raise ValueError("Binary measurement system must declare metres")
        dt, ns, fmt = u16(header, 3216), u16(header, 3220), u16(header, 3224)
        if dt != interval_us or ns != samples or fmt not in FORMATS:
            raise ValueError("Binary sampling or sample representation mismatch")
        width, code = FORMATS[fmt]
        while True:
            trace = stream.read(240)
            if not trace:
                break
            if len(trace) != 240 or len(records) >= MAX_TRACES:
                raise ValueError("Truncated or excessive trace headers")
            digest.update(trace)
            if u16(trace, 114) != ns or u16(trace, 116) != dt:
                raise ValueError("Trace sampling disagrees with binary header")
            scalar = struct.unpack_from(">h", trace, 70)[0]
            units = u16(trace, 88)
            if scalar != coordinate_scalar or units != 1:
                raise ValueError("Coordinate scalar or length-unit declaration mismatch")
            factor = scalar if scalar > 0 else 1 / abs(scalar)
            xy = struct.unpack_from(">iiii", trace, 72)
            sx, sy, rx, ry = [v * factor for v in xy]
            shot = struct.unpack_from(">i", trace, 8)[0]
            receiver = struct.unpack_from(">i", trace, 12)[0]
            data = stream.read(ns * width)
            if len(data) != ns * width:
                raise ValueError("Truncated trace samples")
            digest.update(data)
            values = [v[0] for v in struct.iter_unpack(">" + code, data)]
            if not all(math.isfinite(v) for v in values):
                raise ValueError("Nonfinite trace sample")
            records.append({"index": len(records), "field_record": shot, "trace_in_record": receiver,
                            "source_xy_m": [sx, sy], "receiver_xy_m": [rx, ry],
                            "minimum": min(values), "maximum": max(values),
                            "rms": math.sqrt(sum(float(v)**2 for v in values) / ns)})
    if digest.hexdigest() != sha256:
        raise ValueError("SEG-Y SHA256 mismatch")
    if not records or len({tuple(r["source_xy_m"]) for r in records}) != source_count or len({tuple(r["receiver_xy_m"]) for r in records}) != receiver_count:
        raise ValueError("Declared unique source or receiver count mismatch")
    if len({(tuple(r["source_xy_m"]), tuple(r["receiver_xy_m"])) for r in records}) != len(records):
        raise ValueError("Duplicate source-receiver pair")
    return {"schema": "geophysics.segy-trace-qc/v1", "source_sha256": sha256,
            "sample_format_code": fmt, "interval_us": dt, "samples_per_trace": ns,
            "coordinate_scalar": coordinate_scalar, "coordinate_units": "metres",
            "trace_count": len(records), "traces": records, "inversion_eligible": False,
            "amplitude_units": "not inferred", "truth": None}
