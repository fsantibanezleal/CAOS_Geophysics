"""Maximum grammar dimensions are distinct from byte-boundary controls."""
import hashlib
import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "dimension_control", ROOT / "scripts/qualify_profile_dimension_boundary.py")
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)
sys.path.insert(0, str(ROOT / "data-pipeline"))
import ert
import traveltime


def test_worker_diagnostic_discards_untrusted_output():
    assert control.worker_diagnostic(
        b"Running as unit ...\nprofile_dimension_control_refused:parse\nFinished with result\n") == "parse"
    assert control.worker_diagnostic(b"profile_dimension_control_refused:private/path\n") == "worker_failure"


@pytest.mark.parametrize("method", ["ert_ohm", "traveltime_sgt"])
def test_maximum_profile_dimensions_fit_original_byte_contract(method):
    raw = control.fixture(method)
    assert 0 < len(raw) <= 1_000_000
    assert hashlib.sha256(raw).digest() == hashlib.sha256(control.fixture(method)).digest()
    if method == "ert_ohm":
        survey = ert.parse_ohm_bytes(raw)
        assert (len(survey.sensors_xz_m), len(survey.abmn)) == control.METHODS[method]
        train, held = ert.holdout_indices(survey)
        assert len(train) + len(held) == len(survey.abmn)
        ert.blocked_holdout_indices(survey)
    else:
        survey = traveltime.parse_sgt_bytes(raw)
        assert (len(survey.sensor_xy_m), len(survey.time_s)) == control.METHODS[method]
        assert len(set(survey.shot_geophone[:, 0])) == 1024
        assert len(traveltime.shot_splits(survey, policy="supplied-whole-shot/v1")) == 2
    with pytest.raises(ValueError):
        control.fixture("unknown")
