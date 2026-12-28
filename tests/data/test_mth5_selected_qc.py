import copy
import hashlib
import json

import h5py
import numpy as np
import pytest

import mth5_selected_qc as qc


START = "2024-01-01T00:00:00+00:00"
END = "2024-01-01T00:00:00.990000+00:00"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def request():
    return dict(survey_id="survey", station_id="S1", run_id="R1", sample_rate_hz=100,
                start_utc="2024-01-01T00:00:00.200000Z", end_utc="2024-01-01T00:00:00.600000Z",
                channels=[dict(component="hx", units="nT", azimuth_deg=0, tilt_deg=0),
                          dict(component="hy", units="nT", azimuth_deg=90, tilt_deg=0)])


def make_file(path):
    with h5py.File(path, "w") as root:
        root.attrs.update({"file.type": "MTH5", "file.version": "0.2.0"})
        survey = root.create_group("Experiment/Surveys/survey")
        survey.attrs.update(mth5_type="Survey", id="survey")
        station = survey.create_group("Stations/S1")
        station.attrs.update({"mth5_type": "Station", "id": "S1", "location.datum": "WGS 84",
                              "location.latitude": 35., "location.longitude": -117., "location.elevation": 123.,
                              "orientation.reference_frame": "geographic", "time_period.start": START,
                              "time_period.end": END})
        run = station.create_group("R1")
        run.attrs.update({"mth5_type": "Run", "id": "R1", "sample_rate": 100.,
                          "time_period.start": START, "time_period.end": END})
        for name, az in (("hx", 0.), ("hy", 90.)):
            ds = run.create_dataset(name, data=np.arange(100, dtype=np.int32), compression="gzip")
            ds.attrs.update({"mth5_type": "Magnetic", "type": "magnetic", "component": name, "units": "nT",
                             "measurement_azimuth": az, "measurement_tilt": 0., "sample_rate": 100.,
                             "time_period.start": START, "time_period.end": END})
    return path


def test_selected_samples_and_export_preserve_original(tmp_path):
    path = make_file(tmp_path / "source.h5")
    original = digest(path)
    arrays, receipt = qc.ingest(path, request(), original)
    np.testing.assert_array_equal(arrays["hx"], np.arange(20, 60))
    assert not arrays["hx"].flags.writeable
    assert receipt["source_sha256"] == original
    assert receipt["channels"][0]["first_sample"] == 20
    assert receipt["modelling_eligible"] is receipt["transfer_functions_estimated"] is False
    out = tmp_path / "export"
    exported = qc.write_export(out, arrays, receipt)
    assert exported["samples_archive_sha256"] == digest(out / "samples.npz")
    with np.load(out / "samples.npz", allow_pickle=False) as stored:
        np.testing.assert_array_equal(stored["hy"], arrays["hy"])
    assert json.loads((out / "qc.json").read_bytes()) == exported
    with pytest.raises(FileExistsError):
        qc.write_export(out, arrays, receipt)
    assert digest(path) == original


def test_wrong_tree_hash_and_metadata_fail_closed(tmp_path):
    path = make_file(tmp_path / "source.h5")
    with pytest.raises(qc.MTH5QCError, match="SHA-256"):
        qc.ingest(path, request(), "0" * 64)
    with h5py.File(path, "r+") as root:
        root.attrs["file.version"] = "0.1.0"
    with pytest.raises(qc.MTH5QCError, match="version"):
        qc.ingest(path, request(), digest(path))
    other = tmp_path / "other.h5"
    with h5py.File(other, "w") as root:
        root.create_dataset("waveforms", data=np.arange(100))
    with pytest.raises(qc.MTH5QCError, match="file.type"):
        qc.ingest(other, request(), digest(other))


@pytest.mark.parametrize("field,value,match", [
    ("units", "counts", "units"), ("measurement_azimuth", 45., "orientation"),
    ("sample_rate", 50., "rate"), ("time_period.end", START, "sample count"),
    ("component", "hz", "component"), ("mth5_type", "Electric", "mth5_type"),
])
def test_mismatched_channel_attributes_rejected(tmp_path, field, value, match):
    path = make_file(tmp_path / "source.h5")
    with h5py.File(path, "r+") as root:
        root["/Experiment/Surveys/survey/Stations/S1/R1/hx"].attrs[field] = value
    with pytest.raises(qc.MTH5QCError, match=match):
        qc.ingest(path, request(), digest(path))


def test_no_guessing_time_or_missing_samples(tmp_path):
    path = make_file(tmp_path / "source.h5")
    for field, value in (("start_utc", "2024-01-01T00:00:00.201Z"),
                         ("end_utc", "2024-01-01T00:00:02Z"),
                         ("start_utc", "2024-01-01T00:00:00.200")):
        req = request()
        req[field] = value
        with pytest.raises(qc.MTH5QCError):
            qc.ingest(path, req, digest(path))
    with h5py.File(path, "r+") as root:
        ds = root["/Experiment/Surveys/survey/Stations/S1/R1/hx"]
        ds[30] = 0
        data = np.arange(100, dtype=float)
        data[30] = np.nan
        attrs = dict(ds.attrs)
        del root["/Experiment/Surveys/survey/Stations/S1/R1/hx"]
        root.create_dataset("/Experiment/Surveys/survey/Stations/S1/R1/hx", data=data).attrs.update(attrs)
    with pytest.raises(qc.MTH5QCError, match="Nonfinite"):
        qc.ingest(path, request(), digest(path))


def test_external_and_soft_links_rejected(tmp_path):
    path = make_file(tmp_path / "source.h5")
    with h5py.File(path, "r+") as root:
        run = root["/Experiment/Surveys/survey/Stations/S1/R1"]
        del run["hx"]
        run["hx"] = h5py.ExternalLink("other.h5", "/hx")
    with pytest.raises(qc.MTH5QCError, match="nonlocal"):
        qc.ingest(path, request(), digest(path))
    with h5py.File(path, "r+") as root:
        run = root["/Experiment/Surveys/survey/Stations/S1/R1"]
        del run["hx"]
        run["hx"] = h5py.SoftLink("hy")
    with pytest.raises(qc.MTH5QCError, match="nonlocal"):
        qc.ingest(path, request(), digest(path))


def test_selection_limits_and_duplicate_channels():
    req = request()
    req["channels"].append(copy.deepcopy(req["channels"][0]))
    with pytest.raises(qc.MTH5QCError, match="component"):
        qc.selection(req)
    req = request()
    req["end_utc"] = "2024-01-02T00:00:00Z"
    with pytest.raises(qc.MTH5QCError, match="Window"):
        qc.selection(req)
