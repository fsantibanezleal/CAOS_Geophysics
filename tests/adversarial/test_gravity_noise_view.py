from copy import deepcopy
from pathlib import Path
import sys

import numpy as np
import pytest

import gravity_l2
import gravity_noise_refits as refits
import gravity_survey_l2 as survey
from gravity_survey_view import project_noise_refits
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "numerics"))
from test_gravity_l2_selection import calibration_request


def test_adversarial_noise_view_replays_all_fits_and_preserves_units(monkeypatch):
    request = calibration_request()
    calibration = gravity_l2.calibrate_gravity_l2(request)
    result = refits.refit_gravity_noise(request, calibration)
    def no_optimization(*args, **kwargs):
        raise AssertionError("inspection must not optimize")
    monkeypatch.setattr(gravity_l2, "_solve_partition", no_optimization)
    packet = project_noise_refits(result, request, calibration)
    fits = refits._decode_records(result["records"])["fits"]
    models = [f["model_kg_m3"] for f in fits if f["status"] == "converged"]
    assert len(packet["fits"]) == 32
    assert packet["successful_count"] == len(models)
    assert packet["posterior"] is packet["coverage_calibrated"] is False
    if models:
        expected = np.quantile(np.stack(models), [.05, .5, .95], axis=0)
        for name, values in zip(("p05", "p50", "p95"), expected):
            np.testing.assert_array_equal(packet["quantiles_successful_only"][name], values)
    bad = deepcopy(result)
    bad["successful"][0] = not bad["successful"][0]
    bad["result_sha256"] = survey._digest({k: v for k, v in bad.items() if k != "result_sha256"})
    with pytest.raises(ValueError):
        project_noise_refits(bad, request, calibration)
