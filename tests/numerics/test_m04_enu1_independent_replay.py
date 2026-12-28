"""Small independent controls for the retained ENU replay."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("enu_replay", ROOT / "scripts/replay_m04_enu1_l2.py")
replay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(replay)


def test_pins_are_sha256():
    assert all(len(bytes.fromhex(value)) == 32 for value in replay.PINS.values())


def test_face_penalty_gradient_and_cell_order():
    mesh = {"origin_m": {"data": [0., 0., 0.]}, "widths_x_m": {"data": [2., 4.]},
            "widths_y_m": {"data": [3., 5.]}, "widths_z_m": {"data": [7.]},
            "active": {"data": [True, True, False, True]}}
    bounds, volumes, faces = replay.cell_geometry(mesh)
    assert bounds[1] == (2., 6., 0., 3., 0., 7.)
    assert volumes.tolist() == [42., 84., 140.]
    assert len(faces) == 2
    q = np.array([.2, .7, .4])
    reference = np.array([.1, .1, .1])
    lengths = np.array([2., 3., 4.])
    _, gradient = replay.penalty(q, reference, volumes, faces, lengths)
    step = 1e-6
    for axis in range(3):
        d = np.eye(3)[axis] * step
        plus = replay.penalty(q+d, reference, volumes, faces, lengths)[0]
        minus = replay.penalty(q-d, reference, volumes, faces, lengths)[0]
        assert gradient[axis] == pytest.approx((plus-minus)/(2*step), rel=1e-8)


def test_signed_far_field_matches_dipole():
    field = {"F_nT": 51300., "I_deg": 37., "D_deg": -73.}
    point = np.array([12000., -9000., 16000.])
    bounds = [(-5., 5., -7., 7., -9., 9.)]
    actual = replay.physical_matrix([point], bounds, field)[0, 0]
    i, d = np.deg2rad([field["I_deg"], field["D_deg"]])
    direction = np.array([np.cos(i)*np.sin(d), np.cos(i)*np.cos(d), -np.sin(i)])
    r = np.linalg.norm(point)
    moment_times_mu_over_4pi = .01 * field["F_nT"] * (10*14*18) / (4*np.pi)
    expected = moment_times_mu_over_4pi * (3*np.dot(direction, point)**2/r**5 - 1/r**3)
    assert actual == pytest.approx(expected, rel=3e-4, abs=1e-12)
