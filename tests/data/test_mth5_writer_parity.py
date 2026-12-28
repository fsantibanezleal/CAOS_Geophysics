"""Optional interoperability check using the independent MTH5 writer."""
import hashlib

import numpy as np
import pytest

import mth5_selected_qc as qc
from test_mth5_selected_qc import START, END, request


def test_official_writer_selected_run(tmp_path):
    pytest.importorskip("mth5")
    from mth5.mth5 import MTH5
    from mt_metadata.timeseries import Survey, Station, Run, Magnetic, Electric

    survey = Survey(id="survey")
    station = Station(id="S1")
    station.location.latitude = 35
    station.location.longitude = -117
    station.location.elevation = 123
    station.location.datum = "WGS 84"
    station.orientation.reference_frame = "geographic"
    run = Run(id="R1", sample_rate=100)
    for metadata in (station, run):
        metadata.time_period.start = START
        metadata.time_period.end = END
    path = tmp_path / "official-writer.h5"
    writer = MTH5(file_version="0.2.0")
    writer.open_mth5(path, mode="w")
    try:
        writer.add_survey("survey", survey_metadata=survey)
        writer.add_station("S1", station_metadata=station, survey="survey")
        writer.add_run("S1", "R1", run_metadata=run, survey="survey")
        for name, az in (("hx", 0), ("hy", 90)):
            channel = Magnetic(component=name, units="nT", sample_rate=100,
                               measurement_azimuth=az, measurement_tilt=0)
            channel.time_period.start = START
            channel.time_period.end = END
            writer.add_channel("S1", "R1", name, "magnetic", np.arange(100, dtype=np.int32),
                               channel_metadata=channel, survey="survey")
        electric = Electric(component="ex", units="mV/km", sample_rate=100,
                            measurement_azimuth=0, measurement_tilt=0)
        electric.time_period.start = START
        electric.time_period.end = END
        writer.add_channel("S1", "R1", "ex", "electric", np.arange(100, dtype=np.int32),
                           channel_metadata=electric, survey="survey")
    finally:
        writer.close_mth5()
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    selection = request()
    selection["channels"].append(dict(component="ex", units="mV/km", azimuth_deg=0, tilt_deg=0))
    arrays, receipt = qc.ingest(path, selection, digest)
    np.testing.assert_array_equal(arrays["hx"], np.arange(20, 60))
    assert receipt["channels"][1]["source_path"].endswith("/R1/hy")
    assert receipt["channels"][2]["source_units"] == "milliVolt per kilometer"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
