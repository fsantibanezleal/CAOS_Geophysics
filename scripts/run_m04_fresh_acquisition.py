"""Prospective synthetic M04 diagnostic; never reads S2 or field results."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from magnetic_forward import ENGINE, FRAME, forward_magnetic_with_kernel

SEED = 916407
SD = 0.2
ORIGIN = (-260., -225., -320.)
WIDTHS = ((130.,)*4, (150.,)*3, (130., 190.))
FIELD = (49200., 52., -24.)
WRONG_FIELD = (49200., 30., 38.)
BODY = ((4, .029), (17, .052), (22, .019))
HELD_LINES = (3, 10)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def array_hash(value):
    return sha(np.asarray(value, dtype="<f8", order="C").tobytes())


def geometry():
    # Membership is determined solely by line identity, before data generation.
    xyz = np.array([(-310. + 56.*s, -360. + 72.*line, 62. + 8.*(s % 3))
                    for line in range(12) for s in range(12)])
    held = np.repeat(np.isin(np.arange(12), HELD_LINES), 12)
    return xyz, np.flatnonzero(~held), np.flatnonzero(held)


def direction(field):
    _, inc, dec = field
    i, d = np.deg2rad([inc, dec])
    return np.array([np.cos(i)*np.sin(d), np.cos(i)*np.cos(d), -np.sin(i)])


def truth(xyz, remanent=False):
    # Direct Choclo prism calls; independent of SimPEG's mesh/kernel assembly.
    import choclo
    from choclo.constants import VACUUM_MAGNETIC_PERMEABILITY as mu0
    if importlib.metadata.version("choclo") != "0.3.2":
        raise RuntimeError("Choclo 0.3.2 required")
    b0 = direction(FIELD)*FIELD[0]*1e-9
    out = np.zeros((len(xyz), 3))
    for cell, chi in BODY:
        i, j, k = cell % 4, (cell // 4) % 3, cell // 12
        lo = np.array([ORIGIN[a] + sum(WIDTHS[a][:v]) for a, v in enumerate((i, j, k))])
        hi = lo + [WIDTHS[a][v] for a, v in enumerate((i, j, k))]
        # Choclo uses east, north, UP, including magnetization and output.
        bounds = (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])
        m = chi*b0/mu0
        if remanent and cell == BODY[0][0]:
            m = m + np.array([1.7, -2.1, -0.8])
        for row, (e, n, u) in enumerate(xyz):
            out[row] += np.asarray(choclo.prism.magnetic_field(e, n, u, *bounds, *m))*1e9
    return out @ direction(FIELD)


def kernel(xyz, field):
    request = {"schema": "magnetic-prism-forward-request-1", "engine": ENGINE,
               "frame": dict(FRAME), "mesh": {"origin_m": np.array(ORIGIN),
               "hx_m": np.array(WIDTHS[0]), "hy_m": np.array(WIDTHS[1]),
               "hz_m": np.array(WIDTHS[2]), "active": np.ones(24, dtype=bool)},
               "receivers_m": xyz, "susceptibility_si": np.zeros(24),
               "inducing_field": dict(zip(("amplitude_nt", "inclination_deg", "declination_deg"), field))}
    return forward_magnetic_with_kernel(request)["linear_jacobian_nt_per_si"]


def fit(a, y, train, held):
    from scipy.optimize import lsq_linear
    # q = chi / .01, bounds [0,10]; objective 1/2 ||(A q-y)/SD||^2.
    a = a*.01/SD
    target = y/SD
    at, yt = a[train], target[train]
    result = lsq_linear(at, yt, bounds=(0., 10.), method="bvls", tol=1e-12, max_iter=500)
    # Project roundoff at the bounds, then certify the actual returned model.
    q = np.clip(result.x, 0., 10.)
    bound_projection = float(np.max(np.abs(q-result.x)))
    grad = at.T @ (at @ q - yt)
    scale = max(1., float(np.linalg.norm(at.T @ yt, ord=np.inf)))
    pg = float(np.max(np.abs(q - np.clip(q-grad/scale, 0., 10.))))
    valid = bool(result.success and bound_projection <= 1e-12 and np.isfinite(q).all() and np.isfinite(pg)
                 and np.all(q >= 0.) and np.all(q <= 10.) and pg <= 1e-7)
    residual = (a @ q - target)*SD
    def rms(v):
        return float(np.sqrt(np.mean(v*v)))
    return {"certificate_valid": valid, "bound_projection_q": bound_projection, "solver_status": int(result.status),
            "iterations": int(result.nit), "scaled_projected_gradient": pg,
            "training_rms_nT": rms(residual[train]), "held_rms_nT": rms(residual[held]),
            "held_normalized_rms": rms(residual[held])/SD,
            "held_zero_model_rms_nT": rms(y[held]), "model_sha256": array_hash(q*.01)}


def write_once(path, data):
    with path.open("xb") as stream:
        stream.write(canonical(data) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def run(output):
    output = Path(output).resolve()
    temp = Path("E:/_Temp").resolve()
    if not output.is_relative_to(temp) or output.is_relative_to(ROOT):
        raise ValueError("output must be a new directory under E:/_Temp outside the checkout")
    output.mkdir(parents=True, exist_ok=False)
    xyz, train, held = geometry()
    paths = (Path(__file__).resolve(), ROOT / "data-pipeline/magnetic_forward.py")
    design = {"schema": "m04-fresh-design-2", "seed": SEED, "sd_nT": SD,
              "origin": ORIGIN, "widths": WIDTHS, "field": FIELD, "wrong_field": WRONG_FIELD,
              "bodies": BODY, "held_lines": HELD_LINES, "train_rows": train.tolist(),
              "held_rows": held.tolist(), "geometry_sha256": array_hash(xyz),
              "source_sha256": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths},
              "threshold_normalized_rms": 3., "solver": "scipy-bvls-unregularized-1",
              "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "choclo", "simpeg", "geoana")},
              "field_observations": False, "s2_accessed": False}
    write_once(output / "design.json", design)
    rng = np.random.Generator(np.random.PCG64(SEED))
    noise = rng.normal(0., SD, len(xyz))
    clean = truth(xyz)
    remanent = truth(xyz, remanent=True)
    correct_kernel = kernel(xyz, FIELD)
    wrong_kernel = kernel(xyz, WRONG_FIELD)
    cases = {}
    for name, a, y in (("induced", correct_kernel, clean+noise),
                       ("remanent", correct_kernel, remanent+noise),
                       ("wrong_field", wrong_kernel, clean+noise)):
        cases[name] = {**fit(a, y, train, held), "observations_sha256": array_hash(y)}
    positive = cases["induced"]
    interpretable = positive["certificate_valid"] and positive["held_normalized_rms"] <= 3.
    for name, case in cases.items():
        case["screen"] = ("inconclusive" if not interpretable or not case["certificate_valid"]
                          else "within_screen" if case["held_normalized_rms"] <= 3.
                          else "exceeds_screen")
    receipt = {"schema": "m04-fresh-result-2", "design_sha256": sha(canonical(design)),
               "cases": cases, "positive_control_interpretable": bool(interpretable),
               "claims": {"field_validated": False, "method_accepted": False,
                          "production_solver_validated": False, "s2_modified": False}}
    write_once(output / "result.json", receipt)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.output), indent=2, allow_nan=False))
