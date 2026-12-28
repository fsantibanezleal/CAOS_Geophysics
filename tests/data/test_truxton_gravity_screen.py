"""Exercise the pinned-field screen without redistributing raw measurements."""
import hashlib
import io
import os
from pathlib import Path
import sys

import pytest

import truxton_gravity_screen as screen

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from acquire_truxton_gravity import acquire  # noqa: E402


def test_pinned_bytes_reject_changed_source(tmp_path):
    path = tmp_path / "source"
    path.write_bytes(b"original")
    sha = hashlib.sha256(b"original").hexdigest()
    assert screen.pinned(path, 8, sha) == b"original"
    path.write_bytes(b"modified")
    with pytest.raises(ValueError, match="digest"):
        screen.pinned(path, 8, sha)


def test_original_usgs_screen():
    root = os.environ.get("GEOPHYSICS_TRUXTON_SOURCE")
    if not root:
        pytest.skip("Set GEOPHYSICS_TRUXTON_SOURCE to the private pinned USGS download")
    root = Path(root)
    result = screen.screen(root / "Truxton_AdjustedGravity_tabular.csv",
                           root / "Truxton_AdjustedGravity_tabular.xml")
    assert result["stations"] == 149
    assert result["station_gravity_sd_mgal_range"] == [0.01, 0.043]
    assert result["max_cba_formula_rounding_difference_mgal"] < 0.007
    assert not result["model_eligible"] and not result["inversion_performed"]
    assert result["truth"] is None and result["unresolved"]


def test_acquisition_rejects_unpinned_bytes(tmp_path):
    with pytest.raises(ValueError, match="Provider bytes"):
        acquire(tmp_path, opener=lambda *args, **kwargs: io.BytesIO(b"wrong"))
    assert not list(tmp_path.iterdir())
