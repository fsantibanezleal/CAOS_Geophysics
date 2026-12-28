"""Focused source and geometry controls for the Krause ERT1 inventory."""
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
from ert_krause_inventory import audit, parse_ert1, reciprocal_count  # noqa: E402


def fixture_profile():
    header = ["KrauseSpringsERT1_2m_84e_rs.bin", "2.00", "11", "0",
              "Type of measurement (0=app. resistivity,1=resistance)", "1", "3442", "2", "0"]
    rows = ["4 2 0 4 0 0 0 6 0 -2"] * 3442
    topo = [f"{x},100" for x in range(0, 168, 2)]
    return ("\n".join(header + rows + ["Topography in separate list", "2", "84"]
                      + topo + ["1", "0", "0", "0", "0"]) + "\n").encode("ascii")


def test_preserves_signed_values_and_geometry():
    rows, topo = parse_ert1(fixture_profile())
    assert len(rows) == 3442 and len(topo) == 84
    assert rows[0] == (2, 4, 0, 6, -2)
    assert topo[-1] == (166, 100)


def test_rejects_malformed_profile():
    raw = fixture_profile()
    for bad in (raw.replace(b"6 0 -2", b"6 0 nan", 1),
                raw.replace(b"4 0 0 0", b"2 0 0 0", 1),
                raw.replace(b"4 2 0", b"4 3 0", 1), raw + b"extra\n", b"x" * 217414):
        with pytest.raises(ValueError):
            parse_ert1(bad)


def test_reciprocal_geometry_is_pair_exchange_not_array_name():
    assert reciprocal_count([(1, 2, 3, 4, 1), (4, 3, 2, 1, 2)]) == 1
    assert reciprocal_count([(1, 2, 3, 4, 1), (2, 1, 4, 3, 1)]) == 0


def test_rejects_unpinned_archive(tmp_path):
    path = tmp_path / "wrong.zip"
    path.write_bytes(b"not the USGS release")
    with pytest.raises(ValueError, match="identity mismatch"):
        audit(path)


def test_actual_pinned_release():
    path = os.environ.get("GEOPHYSICS_KRAUSE_ARCHIVE")
    if not path:
        pytest.skip("Set GEOPHYSICS_KRAUSE_ARCHIVE to the original USGS release ZIP")
    result = audit(Path(path))
    assert result["measurement_count"] == 3442
    assert result["electrode_count"] == 84
    assert result["negative_values"] == 1474
    assert result["reciprocal_geometry_pairs"] == 0
    assert result["gps_elevation_disagreements"] == 84
    assert result["inversion_eligible"] is False
