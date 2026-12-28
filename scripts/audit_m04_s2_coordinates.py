"""Audit only the pinned S2 coordinate helper with new, isolated prism controls."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import choclo
from choclo.constants import VACUUM_MAGNETIC_PERMEABILITY as MU0

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "tests/fixtures/magnetic_survey/generate.py"
PIN = "97e4958ef2791510e401230bb19ffec083c33369"
REFLECT = np.array([1., 1., -1.])
BOUNDS = (-60., 40., -35., 45., -180., -100.)
NEAR = np.array([[130., -70., 65.], [-140., 100., 30.], [20., 15., 90.]])
FAR = np.array([[6000., -4200., 5100.], [-7200., 5600., 4300.], [4500., 6800., -5200.]])
FIELDS = ((48700., 0., 90.), (48700., 0., 0.), (48700., 90., 0.), (48700., 37., -73.))


def direction(field):
    _, inc, dec = field
    i, d = np.deg2rad([inc, dec])
    return np.array([np.cos(i)*np.sin(d), np.cos(i)*np.cos(d), -np.sin(i)])


def direct_enu(points, magnetization):
    return np.array([choclo.prism.magnetic_field(*p, *BOUNDS, *magnetization)
                     for p in points])*1e9


def dipole_enu(points, magnetization):
    bounds = np.array(BOUNDS).reshape(3, 2)
    centre = bounds.mean(axis=1)
    moment = magnetization*np.prod(bounds[:, 1]-bounds[:, 0])
    r = points-centre
    distance = np.linalg.norm(r, axis=1)
    unit = r/distance[:, None]
    return MU0/(4*np.pi) * (3*unit*(unit @ moment)[:, None]-moment)/distance[:, None]**3 * 1e9


def simpeg_enu(points, field):
    sys.path.insert(0, str(ROOT / "data-pipeline"))
    from magnetic_forward import ENGINE, FRAME, forward_magnetic
    request = {"schema": "magnetic-prism-forward-request-1", "engine": ENGINE, "frame": dict(FRAME),
               "mesh": {"origin_m": np.array(BOUNDS)[[0, 2, 4]], "hx_m": np.array([100.]),
                        "hy_m": np.array([80.]), "hz_m": np.array([80.]), "active": np.array([True])},
               "receivers_m": points, "susceptibility_si": np.array([.03]),
               "inducing_field": dict(zip(("amplitude_nt", "inclination_deg", "declination_deg"), field))}
    return forward_magnetic(request)["field_components_nt"]


def pinned_generator():
    raw = subprocess.run(["git", "-C", str(ROOT), "show", f"{PIN}:{SOURCE}"],
                         check=True, capture_output=True).stdout
    local = (ROOT / SOURCE).read_bytes().replace(b"\r\n", b"\n")
    if raw.replace(b"\r\n", b"\n") != local:
        raise ValueError("historical generator differs from pinned source")
    spec = importlib.util.spec_from_file_location("pinned_m04_generator", ROOT / SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, hashlib.sha256(raw).hexdigest()


def relative_error(actual, reference):
    return float(np.linalg.norm(actual-reference)/np.linalg.norm(reference))


def audit():
    generator, source_hash = pinned_generator()
    points = np.vstack((NEAR, FAR))
    records = []
    for field in FIELDS:
        m = .03 * field[0]*1e-9/MU0 * direction(field)
        correct = direct_enu(points, m)
        sim = simpeg_enu(points, field)
        historical, _, _ = generator._truth_components(
            points, [{"bounds_enu_m": BOUNDS, "chi_si": .03}], field)
        reflected_prediction = direct_enu(points, REFLECT*m)*REFLECT
        dipole = dipole_enu(FAR, m)
        np.testing.assert_allclose(sim, correct, atol=1e-7, rtol=2e-8)
        np.testing.assert_allclose(historical, reflected_prediction, atol=1e-7, rtol=2e-8)
        if relative_error(correct[len(NEAR):], dipole) > .003:
            raise AssertionError("ENU prism disagrees with far-field dipole")
        records.append({"field_F_I_D": field, "simpeg_choclo_max_abs_nT": float(np.max(abs(sim-correct))),
                        "dipole_relative_error": relative_error(correct[len(NEAR):], dipole),
                        "historical_relative_error": relative_error(historical, correct),
                        "reflected_formula_max_abs_nT": float(np.max(abs(historical-reflected_prediction))),
                        "near_correct_nT": correct[:len(NEAR)].tolist(),
                        "near_historical_nT": historical[:len(NEAR)].tolist()})
    rem = np.array([1.7, -2.1, -.8])
    historical, _, _ = generator._truth_components(
        points, [{"bounds_enu_m": BOUNDS, "remanence_a_per_m": rem.tolist()}], FIELDS[-1])
    correct = direct_enu(points, rem)
    np.testing.assert_allclose(historical, correct*REFLECT, atol=1e-7, rtol=2e-8)
    if relative_error(correct[len(NEAR):], dipole_enu(FAR, rem)) > .003:
        raise AssertionError("remanent ENU prism disagrees with dipole")
    return {"schema": "m04-s2-coordinate-audit-1", "source_commit": PIN,
            "source_sha256": source_hash, "versions": {p: importlib.metadata.version(p)
                for p in ("choclo", "simpeg", "geoana", "numpy")}, "induced_controls": records,
            "remanent_historical_relative_error": relative_error(historical, correct),
            "remanent_reflection_max_abs_nT": float(np.max(abs(historical-correct*REFLECT))),
            "sealed_outer_accessed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(Path("E:/_Temp").resolve()) or output.exists():
        parser.error("output must be a new file under E:/_Temp")
    result = audit()
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"source_sha256": result["source_sha256"], "controls": len(result["induced_controls"]),
                      "output": str(output)}))
