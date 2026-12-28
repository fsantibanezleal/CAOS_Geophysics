"""Exercise maximum-dimensional originals through API admission without a solve."""
import importlib.util
from pathlib import Path

import pytest

from test_profile_jobs import owned_dataset, profile_harness

spec = importlib.util.spec_from_file_location(
    "dimension_control", Path(__file__).resolve().parents[2] / "scripts/qualify_profile_dimension_boundary.py")
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)


@pytest.mark.parametrize("method", ["ert_ohm", "traveltime_sgt"])
def test_maximum_dimensions_reach_owned_queue(make_harness, method):
    harness = profile_harness(make_harness)
    sensors, count = control.METHODS[method]
    project, _, dataset, meta = owned_dataset(harness, control.fixture(method), method, sensors, count)
    response = harness.request("POST", f"/api/projects/{project['id']}/jobs", json={
        "dataset_id": dataset["dataset_id"], "method_id": meta["method"], "parameters": {}})
    assert response.status_code == 202, response.text
