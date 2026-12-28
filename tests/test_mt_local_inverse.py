import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from mt_local_inverse import preview_inverse

OPTIONS = dict(units="mt", sign_convention="+", variance_convention="complex",
               rotation="preserve", rotation_reference=None)
PARAMETERS = dict(thickness_m=[], initial_ohm_m=[80], beta=.001, bootstrap_samples=20, seed=61001)


def test_halfspace_preview_matches_independent_analytic_target():
    result = preview_inverse(ROOT / "data/fixtures/edi/halfspace-100-native.edi", OPTIONS, PARAMETERS)
    assert result["inverse"]["model"][0] == pytest.approx(100, rel=1e-8)
    assert result["inverse"]["metrics"]["withheld_component_wrms"] < 1e-8
    assert result["inverse"]["uncertainty"]["completed"] == 20
    other = result["evaluation_protocol"]["other_component_check"]
    assert other["withheld_wrms"] < 1e-8 and other["used_for_selection"] is False
    assert len(result["evaluation_protocol"]["starts"]) == 3
    assert result["official_parser_verified"] is False and result["truth"] is None
    assert result["screen"]["one_d_inversion_eligible"] is False
    assert sum(result["evaluation_protocol"]["training_mask"]) < len(result["screen"]["frequencies_hz"])


@pytest.mark.parametrize("changes", [
    {"thickness_m": [1], "initial_ohm_m": [80, 100]},
    {"initial_ohm_m": [0]}, {"beta": float("nan")}, {"bootstrap_samples": 1},
    {"seed": True}, {"truth": [100]},
])
def test_invalid_parameters_are_refused(changes):
    with pytest.raises(ValueError):
        preview_inverse(ROOT / "data/fixtures/edi/halfspace-100-native.edi", OPTIONS, {**PARAMETERS, **changes})
