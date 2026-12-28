"""Isolated signed controls for the historical coordinate transform."""
import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("m04_coordinate_audit", ROOT / "scripts/audit_m04_s2_coordinates.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def test_signed_enu_dipole_controls():
    for magnetization in (np.array([1., 0., 0.]), np.array([0., 0., -1.]), np.array([1.7, -2.1, -.8])):
        reference = audit.dipole_enu(audit.FAR, magnetization)
        actual = audit.direct_enu(audit.FAR, magnetization)
        assert audit.relative_error(actual, reference) < .003
        assert np.all(np.sign(actual) == np.sign(reference))


def test_historical_oblique_and_remanent_reflections():
    generator, _ = audit.pinned_generator()
    points = audit.NEAR
    field = audit.FIELDS[-1]
    m = .03*field[0]*1e-9/audit.MU0*audit.direction(field)
    historical, _, _ = generator._truth_components(points, [{"bounds_enu_m": audit.BOUNDS, "chi_si": .03}], field)
    predicted = audit.direct_enu(points, audit.REFLECT*m)*audit.REFLECT
    np.testing.assert_allclose(historical, predicted, atol=1e-7, rtol=2e-8)
    assert audit.relative_error(historical, audit.direct_enu(points, m)) > .1
    rem = np.array([1.7, -2.1, -.8])
    historical, _, _ = generator._truth_components(points, [{"bounds_enu_m": audit.BOUNDS,
        "remanence_a_per_m": rem.tolist()}], field)
    np.testing.assert_allclose(historical, audit.direct_enu(points, rem)*audit.REFLECT, atol=1e-7, rtol=2e-8)


def test_simpeg_signed_components_match_enu_choclo():
    field = audit.FIELDS[-1]
    m = .03*field[0]*1e-9/audit.MU0*audit.direction(field)
    np.testing.assert_allclose(audit.simpeg_enu(audit.NEAR, field), audit.direct_enu(audit.NEAR, m),
                               atol=1e-7, rtol=2e-8)
