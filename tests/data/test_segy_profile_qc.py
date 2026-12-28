"""Synthetic byte-level controls for the declared SEG-Y subset."""
import hashlib
import struct

import pytest
import segy_profile_qc as qc


def fixture(path, mutate=None):
    header = bytearray(3600)
    for offset, value in ((3216, 1000), (3220, 4), (3224, 5), (3254, 1),
                          (3500, 256), (3502, 1), (3504, 0)):
        struct.pack_into(">H", header, offset, value)
    data = bytearray(header)
    for shot in range(2):
        for receiver in range(2):
            trace = bytearray(240)
            struct.pack_into(">ii", trace, 8, shot + 1, receiver + 1)
            struct.pack_into(">h", trace, 70, -100)
            struct.pack_into(">iiii", trace, 72, shot * 10000, 0, receiver * 20000, 0)
            struct.pack_into(">H", trace, 88, 1)
            struct.pack_into(">HH", trace, 114, 4, 1000)
            data.extend(trace)
            data.extend(struct.pack(">ffff", 0, 1, -1, 2))
    if mutate:
        mutate(data)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def inspect(path, digest, **changes):
    options = dict(sha256=digest, source_count=2, receiver_count=2,
                   interval_us=1000, samples=4, coordinate_scalar=-100)
    return qc.inspect(path, **(options | changes))


def test_trace_identity_geometry_and_statistics(tmp_path):
    path = tmp_path / "survey.sgy"
    result = inspect(path, fixture(path))
    assert result["trace_count"] == 4
    assert result["traces"][2]["source_xy_m"] == [100, 0]
    assert result["traces"][1]["receiver_xy_m"] == [200, 0]
    assert result["traces"][0]["rms"] == pytest.approx(1.5 ** .5)
    assert result["truth"] is None and not result["inversion_eligible"]


@pytest.mark.parametrize("offset,format,value", [(3500, ">H", 512), (3254, ">H", 2),
    (3224, ">H", 1), (3600+70, ">h", 0), (3600+88, ">H", 2),
    (3600+114, ">H", 5), (3600+240, ">f", float("nan"))])
def test_rejects_malformed_physics(tmp_path, offset, format, value):
    path = tmp_path / "survey.sgy"
    digest = fixture(path, lambda data: struct.pack_into(format, data, offset, value))
    with pytest.raises(ValueError):
        inspect(path, digest)


def test_rejects_wrong_identity_and_truncation(tmp_path):
    path = tmp_path / "survey.sgy"
    digest = fixture(path)
    with pytest.raises(ValueError):
        inspect(path, "0" * 64)
    path.write_bytes(path.read_bytes()[:-1])
    with pytest.raises(ValueError):
        inspect(path, digest)

def test_cli_exclusive_output_and_rejection(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path
    script = Path(__file__).resolve().parents[2] / "scripts/inspect_segy_profile.py"
    path = tmp_path / "survey.sgy"
    digest = fixture(path)
    output = tmp_path / "qc.json"
    args = [sys.executable, "-B", str(script), str(path), "--sha256", digest,
            "--sources", "2", "--receivers", "2", "--interval-us", "1000",
            "--samples", "4", "--coordinate-scalar", "-100", "--output", str(output)]
    assert subprocess.run(args, capture_output=True).returncode == 0
    original = output.read_bytes()
    assert json.loads(original)["trace_count"] == 4
    assert subprocess.run(args, capture_output=True).returncode != 0
    assert output.read_bytes() == original
