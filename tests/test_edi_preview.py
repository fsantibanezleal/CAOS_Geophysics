import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from edi import screen_edi
from edi_preflight import preview_edi


def test_preview_matches_strict_screen_without_granting_inversion():
    source = ROOT / "data/fixtures/edi/halfspace-100-native.edi"
    preview = preview_edi(source)
    strict = screen_edi(source)
    for key in ("tensor", "observed", "frequencies_hz", "compatibility"):
        assert preview[key] == strict[key]
    assert preview["provenance"]["source_sha256"] == strict["provenance"]["source_sha256"]
    assert preview["provenance"]["official_parser_verified"] is False
    assert strict["provenance"]["parser"] == "mt_metadata.transfer_functions.io.edi.EDI"
    assert preview["one_d_inversion_eligible"] is False
    assert preview["inversion_performed"] is False


@pytest.mark.parametrize("filename,options", [
    ("halfspace-500-ohm-negative.edi", dict(units="ohm", sign_convention="-", variance_convention="complex")),
    ("two-layer-noisy-rotated.edi", dict(units="mt", sign_convention="+", variance_convention="complex")),
])
def test_preflight_parity_for_conventions_and_rotation(filename, options):
    path = ROOT / "data/fixtures/edi" / filename
    preview, strict = preview_edi(path, **options), screen_edi(path, **options)
    for key in ("tensor", "observed", "frequencies_hz", "compatibility"):
        assert preview[key] == strict[key]
    assert preview["one_d_inversion_eligible"] is False


def test_arbitrary_rotation_requires_covariance():
    path = ROOT / "data/fixtures/edi/two-layer-noisy-rotated.edi"
    with pytest.raises(ValueError, match="Arbitrary rotation needs full error covariance"):
        preview_edi(path, rotation="geographic", rotation_reference="geographic-north")
