"""Small byte-custody controls for the Poncha line format."""
import hashlib
import io

import pytest

from magnetic_poncha_custody import reserved_lines, scan_lines


def row(line, lat="38.60293", lon="-106.17401", height="2972.2"):
    record = bytearray(b" "*347)
    for start, stop, value in ((5, 13, str(line)), (54, 67, lat), (67, 80, lon), (164, 172, height)):
        record[start:stop] = value.rjust(stop-start).encode("ascii")
    return bytes(record)+b"\r\n"


def test_poncha_custody_preserves_original_bytes_and_geometry():
    a, b, c = row(12), row(13), row(12, height="3000.0")
    raw = a+b+c
    result = scan_lines(io.BytesIO(raw), len(raw))
    assert result["sha256"] == hashlib.sha256(raw).hexdigest()
    assert result["rows"] == 3 and result["invalid_geometry_rows"] == 0
    assert result["lines"][0]["sha256"] == hashlib.sha256(a+c).hexdigest()
    assert result["lines"][0]["gps_height_m"] == [2972.2, 3000.]


def test_poncha_custody_refuses_truncation_and_flags_geometry():
    raw = row(1, lat="999")
    result = scan_lines(io.BytesIO(raw), len(raw))
    assert result["invalid_geometry_rows"] == 1
    with pytest.raises(ValueError, match="size"):
        scan_lines(io.BytesIO(raw), len(raw)+1)
    with pytest.raises(ValueError, match="unterminated"):
        scan_lines(io.BytesIO(raw[:-2]), len(raw)-2)


def test_poncha_reserved_lines_are_geometry_independent():
    lines = [str(i) for i in range(20)]
    assert reserved_lines(lines) == reserved_lines(list(reversed(lines)))
    assert len(reserved_lines(lines)) == 4
    with pytest.raises(ValueError):
        reserved_lines(lines[:11])
