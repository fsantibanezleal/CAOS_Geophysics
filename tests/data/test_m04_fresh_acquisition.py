"""Bounded protocol checks; the sealed S2 assets are never loaded."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("fresh_m04", ROOT / "scripts/run_m04_fresh_acquisition.py")
fresh = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fresh)


def test_geometry_seals_whole_lines_without_values():
    xyz, train, held = fresh.geometry()
    assert xyz.shape == (144, 3)
    assert len(train) == 120 and len(held) == 24
    assert set(train).isdisjoint(held)
    assert set(train) | set(held) == set(range(144))
    assert set(held // 12) == set(fresh.HELD_LINES)
    assert set(train // 12).isdisjoint(held // 12)


def test_scaled_bounded_diagnostic():
    a = np.array([[1., 0.], [0., 1.], [1., 1.], [2., 1.]])
    result = fresh.fit(a, a @ np.array([.03, .07]), np.array([0, 1, 2]), np.array([3]))
    assert result["certificate_valid"]
    assert result["held_rms_nT"] < 1e-12
    assert result["scaled_projected_gradient"] <= 1e-7


def test_output_must_be_external_to_checkout():
    with pytest.raises(ValueError, match="new directory"):
        fresh.run(ROOT / "forbidden-output")


def test_truth_enu_far_field_dipole():
    from choclo.constants import VACUUM_MAGNETIC_PERMEABILITY as mu0
    xyz = np.array([[18000., -14000., 21000.], [-22000., 19000., 17000.]])
    direction = fresh.direction(fresh.FIELD)
    expected = np.zeros(2)
    for cell, chi in fresh.BODY:
        ijk = (cell % 4, (cell // 4) % 3, cell // 12)
        width = np.array([fresh.WIDTHS[a][i] for a, i in enumerate(ijk)])
        centre = np.array([fresh.ORIGIN[a] + sum(fresh.WIDTHS[a][:i])
                           for a, i in enumerate(ijk)]) + width/2
        moment = chi*fresh.FIELD[0]*1e-9/mu0 * direction * np.prod(width)
        r = xyz-centre
        distance = np.linalg.norm(r, axis=1)
        unit = r/distance[:, None]
        b = mu0/(4*np.pi) * (3*unit*(unit @ moment)[:, None]-moment)/distance[:, None]**3
        expected += (b @ direction)*1e9
    np.testing.assert_allclose(fresh.truth(xyz), expected, rtol=0.003, atol=0.)
