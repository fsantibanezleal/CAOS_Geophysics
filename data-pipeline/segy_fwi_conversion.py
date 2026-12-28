"""Convert an explicitly calibrated, canonical SEG-Y subset to FWI observations.

SEG-Y horizontal coordinates do not establish depth, source signature or amplitude
calibration. These are operator declarations, never inferred from the file.
"""
import hashlib
from pathlib import Path
import struct

from fwi_user_data import receiver_coordinates
from segy_profile_qc import inspect

SOURCES_X = (300, 800, 1275)


def bind_receipt(receipt, *, request, initial):
    """Bind the prepared request and independent starting model to the conversion."""
    source = Path(__file__).resolve()
    return {**receipt, "request_sha256": hashlib.sha256(request).hexdigest(),
            "initial_sha256": hashlib.sha256(initial).hexdigest(),
            "conversion_source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "trace_reader_sha256": hashlib.sha256(source.with_name("segy_profile_qc.py").read_bytes()).hexdigest()}


def convert(path, *, sha256, receivers, samples, coordinate_scalar,
            confirmed_depth, confirmed_amplitude, confirmed_wavelet):
    if receivers not in (20, 40) or type(receivers) is not int:
        raise ValueError("Unsupported receiver count")
    if type(samples) is not int or not 512 <= samples <= 3200:
        raise ValueError("Unsupported sample count")
    if not all(value is True for value in (confirmed_depth, confirmed_amplitude, confirmed_wavelet)):
        raise ValueError("Explicit acquisition and calibration declarations required")
    qc = inspect(path, sha256=sha256, source_count=3, receiver_count=receivers,
                 interval_us=500, samples=samples, coordinate_scalar=coordinate_scalar)
    if qc["sample_format_code"] != 5 or qc["trace_count"] != 3 * receivers:
        raise ValueError("IEEE float32 and a complete canonical acquisition are required")
    rx = [point[0] for point in receiver_coordinates(receivers)]
    expected = {(float(s), 0., float(r), 0.): (i, j)
                for i, s in enumerate(SOURCES_X) for j, r in enumerate(rx)}
    order = []
    for trace in qc["traces"]:
        key = tuple(trace["source_xy_m"] + trace["receiver_xy_m"])
        if key not in expected:
            raise ValueError("Horizontal geometry differs from the canonical local line")
        order.append(expected[key])
    if len(set(order)) != len(expected):
        raise ValueError("Incomplete canonical acquisition")
    output = bytearray(3 * receivers * samples * 4)
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        header = stream.read(3600)
        digest.update(header)
        for shot, receiver in order:
            trace = stream.read(240)
            values = stream.read(samples * 4)
            if len(trace) != 240 or len(values) != samples * 4:
                raise ValueError("Source changed during conversion")
            digest.update(trace)
            digest.update(values)
            offset = (shot * receivers + receiver) * samples * 4
            # Preserve IEEE float32 bits, changing only byte order.
            for n, (value,) in enumerate(struct.iter_unpack(">f", values)):
                if abs(value) > 1e12:
                    raise ValueError("Amplitude exceeds FWI input contract")
                struct.pack_into("<f", output, offset + 4*n, value)
        if stream.read(1) or digest.hexdigest() != sha256:
            raise ValueError("Source changed during conversion")
    energy = [0., 0.]
    for index, (value,) in enumerate(struct.iter_unpack("<f", output)):
        energy[int((index // samples) % receivers % 5 == 2)] += value * value
    if min(energy) <= 0:
        raise ValueError("Both fitting and withheld observations need nonzero energy")
    receipt = {
        "schema": "geophysics.segy-fwi-conversion/v1",
        "source_sha256": sha256, "observed_sha256": hashlib.sha256(output).hexdigest(),
        "observed_shape": [3, receivers, samples], "dtype": "float32-le",
        "source_trace_order_to_output": [list(pair) for pair in order],
        "interval_us": 500, "coordinate_scalar": coordinate_scalar,
        "operator_declarations": {
            "horizontal_frame": "canonical local x, y=0 metres",
            "source_and_receiver_depth_m": 75,
            "amplitude_convention": "Deepwave-scalar-point-source",
            "wavelet": "Ricker-peak-at-1.5-over-f",
        },
        "truth": None, "inversion_performed": False,
    }
    return bytes(output), receipt
