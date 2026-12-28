"""Bounded synthetic diagnosis of M04 representation, penalty and sampling."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
from time import monotonic

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
ORIGIN = (-640., -840., -1600.)
WIDTHS = ((180.,)*8, (280.,)*6, (150., 250., 450., 750.))
FIELD = (51300., -28., 24.)
LENGTHS = (360., 560., 500.)
SEED = 608219
SD = .3
BETA = 1.
VALIDATION_LINES = (2, 5, 8, 11)
BODIES = ((-470., -155., -535., -115., -685., -295., .022),
          (45., 395., 95., 585., -1055., -615., .031))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def array_sha(a):
    return sha(np.asarray(a, dtype="<f8", order="C").tobytes())


def direction():
    i, d = np.deg2rad(FIELD[1:])
    return np.array([np.cos(i)*np.sin(d), np.cos(i)*np.cos(d), -np.sin(i)])


def cells():
    edges = [o + np.r_[0., np.cumsum(w)] for o, w in zip(ORIGIN, WIDTHS)]
    return np.array([[edges[a][ijk[a]+side] for a in range(3) for side in (0, 1)]
                     for k in range(4) for j in range(6) for i in range(8)
                     for ijk in [(i, j, k)]])


def projected_chi(bounds, bodies):
    # Exact cell averages of disjoint, piecewise constant rectangular bodies.
    limits = bounds.reshape(-1, 3, 2)
    volume = np.prod(limits[:, :, 1]-limits[:, :, 0], axis=1)
    chi = np.zeros(len(bounds))
    for body in bodies:
        b = np.array(body[:6]).reshape(3, 2)
        overlap = np.maximum(0., np.minimum(limits[:, :, 1], b[:, 1])
                             - np.maximum(limits[:, :, 0], b[:, 0]))
        chi += body[6]*np.prod(overlap, axis=1)/volume
    return chi


def acquisition():
    # The sparse design is a subset of the dense design. Validation locations
    # are identical in both designs. Membership precedes value generation.
    xyz = np.array([(-755.+65.*s, -765.+139.*line, 68.+6.*(s % 3))
                    for line in range(12) for s in range(24)])
    line = np.repeat(np.arange(12), 24)
    sample = np.tile(np.arange(24), 12)
    validation = np.isin(line, VALIDATION_LINES) & (sample % 2 == 0)
    train = ~np.isin(line, VALIDATION_LINES)
    return xyz, {"sparse": np.flatnonzero(train & (sample % 2 == 0)),
                 "dense": np.flatnonzero(train)}, np.flatnonzero(validation)


def choclo_observable(xyz, bounds, chi):
    import choclo
    from choclo.constants import VACUUM_MAGNETIC_PERMEABILITY as mu0
    if importlib.metadata.version("choclo") != "0.3.2":
        raise RuntimeError("Choclo 0.3.2 required")
    unit = direction()
    moment_density = FIELD[0]*1e-9/mu0 * unit
    components = np.zeros((len(xyz), 3))
    for b, c in zip(bounds, chi):
        if c == 0.:
            continue
        for row, point in enumerate(xyz):
            components[row] += np.asarray(choclo.prism.magnetic_field(*point, *b, *(c*moment_density)))*1e9
    return components @ unit


def production_kernel(xyz):
    from magnetic_forward import ENGINE, FRAME, forward_magnetic
    request = {"schema": "magnetic-prism-forward-request-1", "engine": ENGINE, "frame": dict(FRAME),
               "mesh": {"origin_m": np.array(ORIGIN), "hx_m": np.array(WIDTHS[0]),
                        "hy_m": np.array(WIDTHS[1]), "hz_m": np.array(WIDTHS[2]),
                        "active": np.ones(192, dtype=bool)}, "receivers_m": xyz,
               "susceptibility_si": np.zeros(192),
               "inducing_field": dict(zip(("amplitude_nt", "inclination_deg", "declination_deg"), FIELD))}
    return forward_magnetic(request)["linear_jacobian_nt_per_si"] * .01


def regularization_rows():
    from discretize import TensorMesh
    from magnetic_regularization import MagneticRegularizer
    mesh = TensorMesh([np.asarray(w, dtype=np.float64) for w in WIDTHS], origin=ORIGIN)
    regularizer = MagneticRegularizer(mesh, np.ones(192, dtype=bool), np.zeros(192), np.array(LENGTHS))
    return np.vstack([np.sqrt(t["alpha"])*t["weights"][:, None]*t["derivative"].toarray()
                      for t in regularizer.terms()]), regularizer


def solve(a, y, train, reg, beta):
    from scipy.optimize import lsq_linear
    matrix = a[train]/SD
    target = y[train]/SD
    if beta:
        matrix = np.vstack((matrix, np.sqrt(beta)*reg))
        target = np.r_[target, np.zeros(len(reg))]
    result = lsq_linear(matrix, target, bounds=(0., 10.), method="bvls", tol=1e-10, max_iter=200)
    q = np.clip(result.x, 0., 10.)
    gradient = matrix.T @ (matrix @ q-target)
    scale = max(1., float(np.linalg.norm(matrix.T @ target, np.inf)))
    pg = float(np.max(abs(q-np.clip(q-gradient/scale, 0., 10.))))
    return q, {"solver_success": bool(result.success), "status": int(result.status),
               "iterations": int(result.nit), "scaled_projected_gradient": pg,
               "certificate_valid": bool(result.success and pg <= 1e-7 and np.isfinite(q).all()),
               "model_q_sha256": array_sha(q)}


def write_once(path, value):
    with path.open("xb") as stream:
        stream.write(canonical(value)+b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def run(output):
    output = Path(output).resolve()
    if not output.is_relative_to(Path("E:/_Temp").resolve()) or output.is_relative_to(ROOT):
        raise ValueError("output must be a new directory under E:/_Temp")
    output.mkdir(parents=True, exist_ok=False)
    xyz, training, validation = acquisition()
    design = {"schema": "m04-representation-design-1", "seed": SEED, "sd_nT": SD, "beta": BETA,
              "field": FIELD, "origin": ORIGIN, "widths": WIDTHS, "lengths": LENGTHS, "bodies": BODIES,
              "validation_rows": validation.tolist(), "training_rows": {k: v.tolist() for k, v in training.items()},
              "geometry_sha256": array_sha(xyz), "source_sha256": sha(Path(__file__).read_bytes()),
              "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "choclo", "simpeg", "geoana")},
              "fits": "noisy beta 0 and 1 for both cases and densities; noiseless beta 0 for off-grid",
              "claims": {"field_accepted": False, "method_accepted": False, "historical_data_used": False}}
    write_once(output/"design.json", design)
    started = monotonic()
    bounds = cells()
    chi = projected_chi(bounds, BODIES)
    a = production_kernel(xyz)
    on_grid = choclo_observable(xyz, bounds, chi)
    off_grid = choclo_observable(xyz, [b[:6] for b in BODIES], [b[6] for b in BODIES])
    parity = float(np.max(abs(a @ (chi/.01)-on_grid)))
    if parity > 1e-7:
        raise ValueError("independent on-grid Choclo and production kernel disagree")
    reg, regularizer = regularization_rows()
    probe = chi/.01
    if not np.isclose(np.linalg.norm(reg @ probe)**2, regularizer.evaluate(probe)["phi"], rtol=1e-10, atol=1e-10):
        raise ValueError("augmented penalty differs from production regularization")
    noise = np.random.Generator(np.random.PCG64(SEED)).normal(0., SD, len(xyz))
    results = {}
    rms = lambda v: float(np.sqrt(np.mean(v*v)))
    for case, clean in (("on_grid", on_grid), ("off_grid", off_grid)):
        observed = clean+noise
        for density, train in training.items():
            fits = [("noisy_unregularized", 0., observed), ("noisy_fixed_beta", BETA, observed)]
            if case == "off_grid":
                fits.append(("clean_unregularized", 0., clean))
            for label, beta, target in fits:
                q, certificate = solve(a, target, train, reg, beta)
                predicted = a @ q
                results[f"{case}/{density}/{label}"] = {**certificate, "beta": beta,
                    "train_rms_nT": rms((predicted-target)[train]),
                    "validation_observed_rms_nT": rms((predicted-observed)[validation]),
                    "validation_clean_rms_nT": rms((predicted-clean)[validation])}
            results[f"{case}/{density}/projection"] = {
                "train_clean_rms_nT": rms((a @ probe-clean)[train]),
                "validation_clean_rms_nT": rms((a @ probe-clean)[validation]),
                "validation_zero_rms_nT": rms(observed[validation])}
    report = {"schema": "m04-representation-result-1", "design_sha256": sha(canonical(design)),
              "forward_max_abs_nT": parity, "noise_sha256": array_sha(noise),
              "clean_sha256": {"on_grid": array_sha(on_grid), "off_grid": array_sha(off_grid)},
              "results": results, "elapsed_seconds": monotonic()-started, "claims": design["claims"]}
    write_once(output/"report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = run(args.output)
    print(json.dumps({"forward_max_abs_nT": report["forward_max_abs_nT"],
                      "elapsed_seconds": report["elapsed_seconds"], "cases": len(report["results"])}))
