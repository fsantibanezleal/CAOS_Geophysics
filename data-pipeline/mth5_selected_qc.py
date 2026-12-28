"""Read bounded, explicitly selected MTH5 v0.2.0 time series without estimating TFs."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

import h5py
import numpy as np

MAX_FILE = 200 * 1024 * 1024
MAX_SAMPLES = 100_000
MAX_SOURCE_SAMPLES = 20_000_000
MAX_CHANNELS = 5
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,80}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
KINDS = {"ex": "Electric", "ey": "Electric", "hx": "Magnetic", "hy": "Magnetic", "hz": "Magnetic"}
UNITS = {"Electric": {"counts", "mV/km"}, "Magnetic": {"counts", "nT"}}
# Exact spelling aliases emitted by mt_metadata. No numeric conversion.
SOURCE_UNITS = {"counts": "counts", "digital counts": "counts", "nT": "nT",
                "nanoTesla": "nT", "mV/km": "mV/km", "milliVolt per kilometer": "mV/km"}


class MTH5QCError(ValueError):
    pass


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_hash(stream):
    stream.seek(0)
    digest = hashlib.sha256()
    total = 0
    for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
        total += len(chunk)
        if total > MAX_FILE:
            raise MTH5QCError("Source exceeds 200 MiB")
        digest.update(chunk)
    stream.seek(0)
    return digest.hexdigest()


def utc(value):
    if not isinstance(value, str) or len(value) > 40:
        raise MTH5QCError("Require an explicit UTC timestamp")
    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise MTH5QCError("Invalid timestamp") from error
    if date.tzinfo is None or date.utcoffset() != timedelta(0):
        raise MTH5QCError("Timestamp must have an explicit UTC offset")
    return date.astimezone(timezone.utc)


def finite(value, label):
    if isinstance(value, (bool, str, bytes)):
        raise MTH5QCError(f"Invalid numeric {label}")
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise MTH5QCError(f"Invalid numeric {label}") from error
    if not math.isfinite(result):
        raise MTH5QCError(f"Nonfinite {label}")
    return result


def selection(value):
    if not isinstance(value, dict) or set(value) != {
        "survey_id", "station_id", "run_id", "start_utc", "end_utc", "sample_rate_hz", "channels"
    }:
        raise MTH5QCError("Unexpected selection fields")
    for key in ("survey_id", "station_id", "run_id"):
        if not isinstance(value[key], str) or not IDENTIFIER.fullmatch(value[key]):
            raise MTH5QCError(f"Invalid {key}")
    start, end = utc(value["start_utc"]), utc(value["end_utc"])
    rate = finite(value["sample_rate_hz"], "sample rate")
    if not 0 < rate <= 1000 or end <= start:
        raise MTH5QCError("Invalid rate or time window")
    count = (end - start).total_seconds() * rate
    if not 16 <= round(count) <= MAX_SAMPLES or abs(count - round(count)) > 1e-4:
        raise MTH5QCError("Window must contain 16 to 100000 whole samples")
    channels = value["channels"]
    if not isinstance(channels, list) or not 1 <= len(channels) <= MAX_CHANNELS:
        raise MTH5QCError("Invalid channel count")
    seen = set()
    for ch in channels:
        if not isinstance(ch, dict) or set(ch) != {"component", "units", "azimuth_deg", "tilt_deg"}:
            raise MTH5QCError("Unexpected channel declaration")
        name = ch["component"]
        if (not isinstance(name, str) or name not in KINDS or name in seen
                or not isinstance(ch["units"], str) or ch["units"] not in UNITS[KINDS[name]]):
            raise MTH5QCError("Invalid component or units")
        if not 0 <= finite(ch["azimuth_deg"], "azimuth") < 360 or not -90 <= finite(ch["tilt_deg"], "tilt") <= 90:
            raise MTH5QCError("Invalid channel orientation")
        seen.add(name)
    return start, end, rate, round(count)


def child(group, name, kind):
    """Resolve exactly one local hard link, never an external or soft link."""
    if not isinstance(group, (h5py.File, h5py.Group)):
        raise MTH5QCError("Expected HDF5 group")
    if not isinstance(group.get(name, getlink=True), h5py.HardLink):
        raise MTH5QCError(f"Missing or nonlocal HDF5 object: {name}")
    obj = group[name]
    if not isinstance(obj, kind):
        raise MTH5QCError(f"Wrong HDF5 object type: {name}")
    return obj


def attr(obj, key):
    if key not in obj.attrs:
        raise MTH5QCError(f"Missing {obj.name} attribute {key}")
    aid = obj.attrs.get_id(key)
    if aid.get_space().get_simple_extent_npoints() != 1 or aid.get_storage_size() > 4096:
        raise MTH5QCError(f"Non-scalar or oversized attribute {key}")
    value = obj.attrs[key]
    if isinstance(value, (bytes, np.bytes_)):
        value = value.decode("utf-8", errors="strict")
    if isinstance(value, str) and len(value) > 1024:
        raise MTH5QCError(f"Oversized attribute {key}")
    return value


def require_text(obj, key, expected=None):
    value = attr(obj, key)
    if not isinstance(value, str) or not value or (expected is not None and value != expected):
        raise MTH5QCError(f"Invalid {obj.name} attribute {key}")
    return value


def extent(obj):
    start = utc(require_text(obj, "time_period.start"))
    end = utc(require_text(obj, "time_period.end"))
    if end < start:
        raise MTH5QCError("Invalid source time extent")
    return start, end


def read_selected(root, request):
    start, end, rate, count = selection(request)
    if require_text(root, "file.type") != "MTH5" or require_text(root, "file.version") != "0.2.0":
        raise MTH5QCError("Require MTH5 file.type and version 0.2.0")
    experiment = child(root, "Experiment", h5py.Group)
    surveys = child(experiment, "Surveys", h5py.Group)
    survey = child(surveys, request["survey_id"], h5py.Group)
    require_text(survey, "mth5_type", "Survey")
    require_text(survey, "id", request["survey_id"])
    stations = child(survey, "Stations", h5py.Group)
    station = child(stations, request["station_id"], h5py.Group)
    require_text(station, "mth5_type", "Station")
    require_text(station, "id", request["station_id"])
    datum = require_text(station, "location.datum")
    if datum not in {"WGS 84", "WGS84"} or require_text(station, "orientation.reference_frame") != "geographic":
        raise MTH5QCError("Require explicit WGS84 location and geographic orientation")
    lat, lon, elev = (finite(attr(station, "location." + k), k) for k in ("latitude", "longitude", "elevation"))
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise MTH5QCError("Invalid station coordinates")
    station_start, station_end = extent(station)
    run = child(station, request["run_id"], h5py.Group)
    require_text(run, "mth5_type", "Run")
    require_text(run, "id", request["run_id"])
    run_start, run_end = extent(run)
    if run_start < station_start or run_end > station_end:
        raise MTH5QCError("Run extends beyond station")
    if not math.isclose(finite(attr(run, "sample_rate"), "run rate"), rate, rel_tol=1e-12):
        raise MTH5QCError("Run sample rate differs")
    arrays, records = {}, []
    for spec in request["channels"]:
        name = spec["component"]
        ds = child(run, name, h5py.Dataset)
        kind = KINDS[name]
        require_text(ds, "mth5_type", kind)
        require_text(ds, "type", kind.lower())
        require_text(ds, "component", name)
        source_units = require_text(ds, "units")
        if SOURCE_UNITS.get(source_units) != spec["units"]:
            raise MTH5QCError(f"Invalid {ds.name} attribute units")
        az = finite(attr(ds, "measurement_azimuth"), "azimuth")
        tilt = finite(attr(ds, "measurement_tilt"), "tilt")
        if not math.isclose((az - spec["azimuth_deg"] + 180) % 360 - 180, 0, abs_tol=1e-6) or not math.isclose(
            tilt, spec["tilt_deg"], abs_tol=1e-6
        ):
            raise MTH5QCError(f"Channel orientation differs: {name}")
        if not math.isclose(finite(attr(ds, "sample_rate"), "channel rate"), rate, rel_tol=1e-12):
            raise MTH5QCError(f"Channel rate differs: {name}")
        if (ds.ndim != 1 or ds.dtype.kind not in "iuf" or ds.dtype.itemsize > 8
                or not 16 <= ds.shape[0] <= MAX_SOURCE_SAMPLES or ds.is_virtual or ds.external):
            raise MTH5QCError(f"Unsupported channel storage: {name}")
        if ds.chunks and math.prod(ds.chunks) * ds.dtype.itemsize > 8 * 1024 * 1024:
            raise MTH5QCError("Oversized HDF5 chunk")
        plist = ds.id.get_create_plist()
        if any(plist.get_filter(i)[0] not in {1, 2, 3, 32000} for i in range(plist.get_nfilters())):
            raise MTH5QCError("Unsupported HDF5 filter")
        ch_start, ch_end = extent(ds)
        last_offset = (ch_end - ch_start).total_seconds() * rate
        if abs(last_offset - (ds.shape[0] - 1)) > 1e-4:
            raise MTH5QCError("Channel time extent disagrees with sample count")
        if ch_start < run_start or ch_end > run_end:
            raise MTH5QCError("Channel extends beyond run")
        offset = (start - ch_start).total_seconds() * rate
        first = round(offset)
        if abs(offset - first) > 1e-4 or first < 0 or first + count > ds.shape[0]:
            raise MTH5QCError("Requested window is outside or off the channel sample grid")
        samples = np.asarray(ds[first:first + count])
        if samples.shape != (count,) or not np.isfinite(samples).all():
            raise MTH5QCError("Nonfinite or incomplete selected samples")
        samples.setflags(write=False)
        arrays[name] = samples
        packed = samples.astype(samples.dtype.newbyteorder("<"), copy=False).tobytes()
        as_float = samples.astype(np.float64)
        with np.errstate(over="ignore", invalid="ignore"):
            mean, std = float(as_float.mean()), float(as_float.std())
        if not math.isfinite(mean) or not math.isfinite(std):
            raise MTH5QCError("Selected samples exceed supported QC numeric range")
        records.append(dict(component=name, type=kind.lower(), units=spec["units"], source_units=source_units,
                            azimuth_deg=az, tilt_deg=tilt,
                            source_path=ds.name, source_start_utc=ch_start.isoformat(), source_end_utc=ch_end.isoformat(),
                            source_sample_count=ds.shape[0], first_sample=first, sample_count=count,
                            dtype=samples.dtype.str, sample_sha256=sha(packed), minimum=float(as_float.min()),
                            maximum=float(as_float.max()), mean=mean,
                            std=std, constant=bool(np.all(samples == samples[0]))))
    return arrays, dict(station_location=dict(latitude_deg=lat, longitude_deg=lon, elevation_m=elev, datum=datum),
                        orientation_reference="geographic", station_start_utc=station_start.isoformat(),
                        station_end_utc=station_end.isoformat(), run_start_utc=run_start.isoformat(),
                        run_end_utc=run_end.isoformat(), channels=records)


def ingest(path, request, expected_sha256):
    path = Path(path)
    if not isinstance(expected_sha256, str) or not SHA.fullmatch(expected_sha256):
        raise MTH5QCError("Require the original source SHA-256")
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= MAX_FILE:
        raise MTH5QCError("Source must be a regular file within 200 MiB")
    try:
        with path.open("rb") as stream:
            source_bytes = os.fstat(stream.fileno()).st_size
            if not 0 < source_bytes <= MAX_FILE:
                raise MTH5QCError("Source exceeds 200 MiB")
            if file_hash(stream) != expected_sha256:
                raise MTH5QCError("Source SHA-256 mismatch")
            with h5py.File(stream, "r") as root:
                arrays, evidence = read_selected(root, request)
            if file_hash(stream) != expected_sha256:
                raise MTH5QCError("Source changed during read")
    except (OSError, UnicodeError, RuntimeError, KeyError) as error:
        raise MTH5QCError(f"HDF5 read failed: {error}") from error
    receipt = dict(schema="geophysics.mth5-selected-qc/v1", source_sha256=expected_sha256,
                   source_bytes=source_bytes, selection=request, selection_sha256=sha(canonical(request)),
                   implementation_sha256=sha(Path(__file__).read_bytes()), h5py_version=h5py.__version__,
                   **evidence, transfer_functions_estimated=False, modelling_eligible=False,
                   scope="Selected source samples only. No response correction, resampling or MT transfer estimation.")
    return arrays, receipt


def write_export(output, arrays, receipt):
    output.mkdir(parents=True, exist_ok=False)
    with (output / "samples.npz").open("xb") as stream:
        np.savez(stream, **arrays)
    receipt = dict(receipt, samples_archive_sha256=sha((output / "samples.npz").read_bytes()))
    with (output / "qc.json").open("xb") as stream:
        stream.write(canonical(receipt))
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory on E:/_Temp or E:/_Datos")
    args = parser.parse_args()
    try:
        output = args.output.resolve()
        if not args.output.is_absolute() or not any(output.is_relative_to(Path(p).resolve()) for p in ("E:/_Temp", "E:/_Datos")):
            raise MTH5QCError("Output must be under E:/_Temp or E:/_Datos")
        if args.selection.stat().st_size > 16384:
            raise MTH5QCError("Selection exceeds 16 KiB")
        request = json.loads(args.selection.read_bytes())
        arrays, receipt = ingest(args.source, request, args.sha256)
        write_export(output, arrays, receipt)
        print(receipt["source_sha256"])
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(f"MTH5 selection rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
