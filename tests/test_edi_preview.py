import sys
from pathlib import Path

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
