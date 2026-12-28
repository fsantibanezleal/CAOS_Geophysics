"""Compare fixed M04 mesh resolutions on a fresh synthetic development control."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
from time import monotonic

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import lsq_linear

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import replay_m04_enu1_l2 as oracle

ORIGIN = (-640., -840., -1600.)
WIDTHS = ((180.,)*8, (280.,)*6, (150., 250., 450., 750.))
FIELD = {"F_nT": 48700., "I_deg": -46., "D_deg": 18.}
BODIES = [((-515., -215., -610., -265., -820., -340.), 1.9),
          ((115., 460., 175., 535., -1110., -705.), 2.7)]  # q = chi / 0.01
SEED, SD, BETA = 826471, .3, 1.
LENGTHS = np.array([360., 560., 500.])
MESHES = {"coarse": (1, 1, 1), "vertical": (1, 1, 2), "horizontal": (2, 2, 1)}
VALIDATION_LINES = (2, 5, 8, 11)


def geometry(factors):
    widths = [np.repeat(np.asarray(w)/factor, factor) for w, factor in zip(WIDTHS, factors)]
    n = int(np.prod([len(w) for w in widths]))
    mesh = {f"widths_{axis}_m": {"data": w.tolist()} for axis, w in zip("xyz", widths)}
    mesh.update(origin_m={"data": list(ORIGIN)}, active={"data": [True]*n})
    return oracle.cell_geometry(mesh)


def penalty_matrix(volumes, faces):
    weights = volumes / volumes.sum()
    n = len(weights)
    matrix = np.zeros((n + len(faces), n))
    matrix[np.arange(n), np.arange(n)] = np.sqrt(weights)
    for row, (axis, left, right, distance) in enumerate(faces, start=n):
        scale = LENGTHS[axis] * np.sqrt((weights[left]+weights[right])/2) / distance
        matrix[row, left], matrix[row, right] = -scale, scale
    return matrix


def fit_l2(a, observed, reg):
    """Solve the bounded quadratic through its Cholesky least squares form.

    Check the result against the original uncompressed operands.
    """
    weighted = a / SD
    target = observed / SD
    hessian = weighted.T @ weighted + BETA * (reg.T @ reg)
    rhs = weighted.T @ target
    upper = cholesky(hessian, lower=False, check_finite=True)
    reduced_target = solve_triangular(upper.T, rhs, lower=True)
    solution = lsq_linear(upper, reduced_target, bounds=(0., 10.), method="bvls", tol=1e-12, max_iter=1000)
    q = np.clip(solution.x, 0., 10.)
    # BVLS may return an active bound a fraction of an ulp away from zero.
    # Only restore bounds explicitly marked active and reject larger changes.
    before = solution.x.copy()
    q[solution.active_mask == -1] = 0.
    q[solution.active_mask == 1] = 10.
    projection = float(np.max(abs(q - before)))
    if projection > 1e-12:
        raise ValueError("BVLS active bound projection exceeds 1e-12 q")
    gradient = 2 * (weighted.T @ (weighted @ q - target) + BETA * reg.T @ (reg @ q))
    projected = gradient.copy()
    projected[(q == 0) & (gradient > 0)] = 0
    projected[(q == 10) & (gradient < 0)] = 0
    kkt = float(np.max(abs(projected)) / max(1., float(np.max(abs(2*rhs)))))
    return q, {"solver_success": bool(solution.success), "iterations": int(solution.nit),
               "active_bound_projection_q": projection,
               "normalized_projected_kkt": kkt, "certified": bool(solution.success and kkt <= 1e-12),
               "model_penalty": float(np.linalg.norm(reg @ q)**2),
               "model_sha256": oracle.sha(q.astype("<f8").tobytes())}


def write_once(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run(output):
    output = output.resolve()
    if not output.is_relative_to(Path("E:/_Temp").resolve()) or output.is_relative_to(ROOT):
        raise ValueError("Output must be a new directory under E:/_Temp")
    output.mkdir(parents=True, exist_ok=False)
    xyz = np.array([[-710.+71.*s, -800.+145.*line, 72.+7.*(s % 4)]
                    for line in range(12) for s in range(20)])
    lines = np.repeat(np.arange(12), 20)
    train = np.flatnonzero(~np.isin(lines, VALIDATION_LINES))
    validation = np.flatnonzero(np.isin(lines, VALIDATION_LINES))
    design = {"schema": "m04-mesh-diagnostic-design-1", "seed": SEED, "sd_nT": SD,
              "beta": BETA, "origin": ORIGIN, "widths": WIDTHS, "meshes": MESHES,
              "field": FIELD, "bodies_bounds_and_q": BODIES, "lengths_m": LENGTHS.tolist(),
              "bounds_q": [0., 10.], "reference_q": 0., "validation_lines": VALIDATION_LINES,
              "train_rows": train.tolist(), "validation_rows": validation.tolist(),
              "geometry_sha256": oracle.sha(xyz.astype("<f8").tobytes()),
              "source_sha256": {p.name: oracle.sha(p.read_bytes()) for p in
                                (Path(__file__), Path(oracle.__file__))},
              "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "choclo")},
              "claims": {"outer_scored": False, "field_accepted": False, "method_accepted": False}}
    write_once(output / "design.json", design)
    started = monotonic()
    clean = sum(oracle.physical_matrix(xyz, [bounds], FIELD)[:, 0] * q for bounds, q in BODIES)
    noise = np.random.Generator(np.random.PCG64(SEED)).normal(0., SD, len(xyz))
    observed = clean + noise
    fitted = {}
    for name, factors in MESHES.items():
        t0 = monotonic()
        bounds, volumes, faces = geometry(factors)
        a = oracle.physical_matrix(xyz[train], bounds, FIELD)
        reg = penalty_matrix(volumes, faces)
        q, certificate = fit_l2(a, observed[train], reg)
        train_residual = observed[train] - a @ q
        write_once(output / (name + "-model.json"), q.tolist())
        fitted[name] = (bounds, q, certificate, train_residual, monotonic()-t0)
    results = {}
    for name, (bounds, q, certificate, train_residual, seconds) in fitted.items():
        predicted = oracle.physical_matrix(xyz[validation], bounds, FIELD) @ q
        residual = observed[validation] - predicted
        clean_residual = clean[validation] - predicted
        rms = lambda x: float(np.sqrt(np.mean(x*x)))
        results[name] = {**certificate, "cells": len(q), "fit_seconds": seconds,
                         "train_rms_nT": rms(train_residual), "validation_rms_nT": rms(residual),
                         "validation_phi_d": float(np.sum((residual/SD)**2)),
                         "validation_clean_rms_nT": rms(clean_residual)}
    report = {"schema": "m04-mesh-diagnostic-result-1", "design_sha256": oracle.sha((output / "design.json").read_bytes()),
              "observed_sha256": oracle.sha(observed.astype("<f8").tobytes()), "results": results,
              "elapsed_seconds": monotonic()-started, "claims": design["claims"]}
    write_once(output / "report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps(result["results"], indent=2))
