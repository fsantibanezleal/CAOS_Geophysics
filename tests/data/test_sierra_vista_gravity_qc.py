import hashlib
import struct

import pytest

import sierra_vista_gravity_qc as qc


def row():
    return dict(zip(qc.FIELDS, ("fixture", 31.5, -110.2, 979000000.0, 3.0,
                                979000004.0, 4.0, 4.0, 5.0, 0.1, 0.2, 1400.0, 0.03)))


def dbf():
    widths = [12] + [20] * (len(qc.FIELDS) - 1)
    header = 33 + 32 * len(widths)
    stride = 1 + sum(widths)
    b = bytearray(header)
    struct.pack_into("<IHH", b, 4, 1, header, stride)
    for i, (name, width) in enumerate(zip(qc.FIELDS, widths)):
        pos = 32 + 32 * i
        b[pos:pos + len(name)] = name.encode("ascii")
        b[pos + 11] = ord("C" if i == 0 else "N")
        b[pos + 16] = width
    b[-1] = 13
    values = list(row().values())
    b.extend(b" ")
    for value, width in zip(values, widths):
        b.extend(str(value).encode("ascii").rjust(width))
    b.append(26)
    return bytes(b)


def shp():
    b = bytearray(100)
    struct.pack_into(">i", b, 0, 9994)
    struct.pack_into(">i", b, 24, 128 // 2)
    struct.pack_into("<ii", b, 28, 1000, 1)
    return bytes(b) + struct.pack(">ii", 1, 10) + struct.pack("<idd", 1, -110.2, 31.5)


def test_decode_and_independent_qc():
    rows = qc.read_dbf(dbf())
    points = qc.read_points(shp())
    result = qc.quality(rows, points)
    assert result["rows"] == 1
    assert result["max_change_arithmetic_error_microgal"] == 0
    assert result["max_change_sd_quadrature_error_microgal"] == 0
    assert result["geometry_attribute_differences_over_1e_6_degrees"] == 0
    result = qc.quality(rows, [(-110.201, 31.5)])
    assert result["geometry_attribute_differences_over_1e_6_degrees"] == 1


def test_reject_corruption_and_false_precision():
    with pytest.raises(ValueError):
        qc.read_dbf(dbf()[:-2])
    with pytest.raises(ValueError):
        qc.read_points(shp()[:-1])
    for change in ({"sd_2015": 0}, {"dg_uGal": 100}, {"dg_sd_uGal": 10}, {"Lat": 91}):
        with pytest.raises(ValueError):
            qc.quality([{**row(), **change}], [(-110.2, 31.5)])
    with pytest.raises(ValueError, match="Duplicate"):
        qc.quality([row(), row()], [(-110.2, 31.5)] * 2)


def test_source_binding_and_no_automatic_admission(tmp_path, monkeypatch):
    data = {".dbf": dbf(), ".shp": shp(), ".prj": b"synthetic reference"}
    pins = {}
    for suffix, body in data.items():
        (tmp_path / (qc.STEM + suffix)).write_bytes(body)
        pins[suffix] = (len(body), hashlib.sha256(body).hexdigest())
    with pytest.raises(ValueError, match="size"):
        qc.inspect(tmp_path)
    monkeypatch.setattr(qc, "PINS", pins)
    result = qc.inspect(tmp_path)
    assert result["modelling_eligible"] is False
    assert result["qc"]["rows"] == 1
    (tmp_path / (qc.STEM + ".prj")).write_bytes(b"X" * len(data[".prj"]))
    with pytest.raises(ValueError, match="SHA-256"):
        qc.inspect(tmp_path)
