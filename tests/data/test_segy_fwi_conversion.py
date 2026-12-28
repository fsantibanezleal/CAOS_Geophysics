"""Canonical acquisition conversion preserves original samples and geometry."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

import pytest

from fwi_user_data import admit, receiver_coordinates
from segy_fwi_conversion import convert

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from verify_segy_fwi import verify  # noqa: E402


def survey(path, *, change_geometry=False, receivers=20):
    samples = 512
    header = bytearray(3600)
    for offset, value in ((3216, 500), (3220, samples), (3224, 5), (3254, 1),
                          (3500, 256), (3502, 1), (3504, 0)):
        struct.pack_into(">H", header, offset, value)
    data = bytearray(header)
    expected = bytearray(3 * receivers * samples * 4)
    # Reverse acquisition order to exercise physical reindexing.
    for shot in reversed(range(3)):
        for receiver in reversed(range(receivers)):
            trace = bytearray(240)
            struct.pack_into(">ii", trace, 8, shot + 1, receiver + 1)
            struct.pack_into(">h", trace, 70, -100)
            sx = (300, 800, 1275)[shot] + int(change_geometry)
            rx = receiver_coordinates(receivers)[receiver][0]
            struct.pack_into(">iiii", trace, 72, int(sx * 100), 0, int(rx * 100), 0)
            struct.pack_into(">H", trace, 88, 1)
            struct.pack_into(">HH", trace, 114, samples, 500)
            values = [float(1 + shot * receivers + receiver + i / 512) for i in range(samples)]
            data.extend(trace)
            data.extend(struct.pack(">" + "f" * samples, *values))
            start = (shot * receivers + receiver) * samples * 4
            struct.pack_into("<" + "f" * samples, expected, start, *values)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest(), bytes(expected)


def options(sha):
    return dict(sha256=sha, receivers=20, samples=512, coordinate_scalar=-100,
                confirmed_depth=True, confirmed_amplitude=True, confirmed_wavelet=True)


@pytest.mark.parametrize("receivers", [20, 40])
def test_conversion_preserves_samples_and_source_order(tmp_path, receivers):
    path = tmp_path / "line.sgy"
    sha, expected = survey(path, receivers=receivers)
    actual, receipt = convert(path, **(options(sha) | {"receivers": receivers}))
    assert actual == expected
    assert receipt["source_sha256"] == sha
    assert receipt["observed_sha256"] == hashlib.sha256(expected).hexdigest()
    assert receipt["source_trace_order_to_output"][0] == [2, receivers - 1]
    assert receipt["truth"] is None and not receipt["inversion_performed"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha


def test_conversion_rejects_geometry_and_missing_declarations(tmp_path):
    path = tmp_path / "line.sgy"
    sha, _ = survey(path, change_geometry=True)
    with pytest.raises(ValueError, match="geometry"):
        convert(path, **options(sha))
    with pytest.raises(ValueError, match="declarations"):
        convert(path, **(options(sha) | {"confirmed_wavelet": False}))


def test_conversion_cli_reopens_without_overwrite(tmp_path):
    path = tmp_path / "line.sgy"
    sha, expected = survey(path)
    initial = tmp_path / "initial.f32"
    initial.write_bytes(struct.pack("<f", 2200) * (96 * 128))
    output = tmp_path / "prepared"
    script = Path(__file__).resolve().parents[2] / "scripts/prepare_segy_fwi.py"
    args = [sys.executable, "-B", str(script), str(path), "--sha256", sha,
            "--initial", str(initial), "--output", str(output), "--id", "test",
            "--citation", "Controlled fixture", "--rights", "CC0", "--scope", "synthetic-control",
            "--receivers", "20", "--samples", "512", "--coordinate-scalar", "-100",
            "--confirm-depth-75m", "--confirm-deepwave-amplitude", "--confirm-ricker-wavelet",
            "--frequency-hz", "8", "--beta", "0.01", "--iterations-per-stage", "1"]
    assert subprocess.run(args, capture_output=True).returncode == 0
    _, raw = admit(output / "input")
    assert raw["observed.f32"] == expected
    receipt = (output / "conversion.json").read_bytes()
    assert json.loads(receipt)["source_sha256"] == sha
    assert verify(path, output)["source_sha256"] == sha
    assert subprocess.run(args, capture_output=True).returncode != 0
    assert (output / "conversion.json").read_bytes() == receipt
    changed = json.loads(receipt)
    changed["operator_declarations"]["source_and_receiver_depth_m"] = 80
    (output / "conversion.json").write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="receipt"):
        verify(path, output)
