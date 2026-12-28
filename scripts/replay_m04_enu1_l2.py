"""Independently replay the retained ENU1 L2 fold without reading outer values."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

# File identities from the retained development evidence.
PINS = {
    "intent.json": "616757de07a03692959e4b8a671ceda95e59d61f31780ca571558b1d1c24b0c4",
    "report.json": "f7d13293b4e21e337cfd33c27a87037d8c89c0739480a3f4861dcfadc6a6ada3",
    "request.json": "2d724645566badbd3d8c9f80337fc2df401bf3b4b2080f3229f34dd14e811651",
    "original.csv": "91aff7dbffde5840a7bd990106728a50f021d9af36b6fffcfef8bbf78ac66234",
    "model_q.json": "ba6a6f9b05bdd1d2e8499fcf0b94c3c0a03d294fc53dd228c4948296fddf8f24",
}
MODEL_SHA = "95cf6c41d95c9619bba18f1ec0b205f4046ee921c1d1a5d0bf850b82dc2f1bca"
SEAL = "7b29f2ca2103c232bddf644d295a411ed06ead8f4286a7117303823a5495e133"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_files(folder):
    files = {}
    for name, expected in PINS.items():
        raw = (folder / name).read_bytes()
        if sha(raw) != expected:
            raise ValueError(f"Retained source identity differs for {name}")
        files[name] = raw
    return files


def physical_matrix(points, bounds, field):
    """Linear TMI per q from direct ENU Choclo prisms, independent of SimPEG."""
    import choclo
    from choclo.constants import VACUUM_MAGNETIC_PERMEABILITY as mu0

    if importlib.metadata.version("choclo") != "0.3.2":
        raise ValueError("Choclo 0.3.2 required")
    inc, dec = np.deg2rad([field["I_deg"], field["D_deg"]])
    direction = np.array([np.cos(inc)*np.sin(dec), np.cos(inc)*np.cos(dec), -np.sin(inc)])
    magnetization = .01 * float(field["F_nT"]) * 1e-9 / mu0 * direction
    matrix = np.empty((len(points), len(bounds)), dtype=np.float64)
    for j, cell in enumerate(bounds):
        for i, point in enumerate(points):
            vector = choclo.prism.magnetic_field(*point, *cell, *magnetization)
            matrix[i, j] = np.dot(direction, vector) * 1e9
    return matrix


def cell_geometry(mesh):
    """Construct x-fast cell bounds and active face weights from declared widths."""
    widths = [np.array(mesh[f"widths_{axis}_m"]["data"]) for axis in "xyz"]
    edges = [o + np.r_[0., np.cumsum(w)] for o, w in zip(mesh["origin_m"]["data"], widths)]
    shape = tuple(map(len, widths))
    active = np.asarray(mesh["active"]["data"], dtype=bool).reshape(shape, order="F")
    cells = [(i, j, k) for k in range(shape[2]) for j in range(shape[1])
             for i in range(shape[0]) if active[i, j, k]]
    bounds = [tuple(edges[a][p[a]+s] for a in range(3) for s in (0, 1)) for p in cells]
    volumes = np.array([np.prod([widths[a][p[a]] for a in range(3)]) for p in cells])
    index = {p: n for n, p in enumerate(cells)}
    faces = []
    for n, p in enumerate(cells):
        for axis in range(3):
            neighbor = list(p)
            neighbor[axis] += 1
            other = index.get(tuple(neighbor))
            if other is None:
                continue
            distance = (widths[axis][p[axis]] + widths[axis][neighbor[axis]]) / 2
            faces.append((axis, n, other, distance))
    return bounds, volumes, faces


def penalty(q, reference, volumes, faces, lengths):
    delta = q - reference
    weights = volumes / volumes.sum()
    value = float(np.dot(weights, delta**2))
    gradient = 2 * weights * delta
    for axis, left, right, distance in faces:
        weight = lengths[axis]**2 * (weights[left]+weights[right]) / (2*distance**2)
        difference = delta[right] - delta[left]
        value += weight * difference**2
        gradient[left] -= 2 * weight * difference
        gradient[right] += 2 * weight * difference
    return float(value), gradient


def replay(folder):
    from magnetic_survey_json import parse_request
    from magnetic_survey import plan_geometry
    from magnetic_fit_assembly import read_selected_likelihood

    files = checked_files(folder)
    intent, report = (json.loads(files[n]) for n in ("intent.json", "report.json"))
    q = np.asarray(json.loads(files["model_q.json"]), dtype=np.float64)
    if sha(q.astype("<f8").tobytes()) != MODEL_SHA or not np.isfinite(q).all() or np.any((q < 0) | (q > 10)):
        raise ValueError("Model identity or bounds differ")
    handle = parse_request(files["request.json"])
    plan, meta = plan_geometry(handle), handle.metadata()
    if (plan["identity"]["seal_sha256"] != SEAL or intent["geometry_seal_sha256"] != SEAL
            or intent["fold"] != 0 or intent["beta"] != 1. or meta["processing"]["quantity"] != "linear_tmi_nT"
            or meta["source"]["original_sha256"] != PINS["original.csv"]
            or report["validation"]["model_q_sha256"] != MODEL_SHA):
        raise ValueError("Retained fold identity differs")
    fold = plan["partition"]["folds"][0]
    fit = tuple(fold["fit_rows"]["data"])
    validation = tuple(fold["validation_rows"]["data"])
    outer = set(plan["partition"]["outer_rows"]["data"])
    if not fit or not validation or set(fit) & set(validation) or (set(fit) | set(validation)) & outer:
        raise ValueError("Partition overlap")
    if list(fit) != intent["fit_rows"] or list(validation) != intent["validation_rows"]:
        raise ValueError("Retained row identities differ")
    mesh = meta["geometry"]["mesh"]
    bounds, volumes, faces = cell_geometry(mesh)
    if len(bounds) != len(q):
        raise ValueError("Model and active cells differ")
    points = np.asarray(meta["geometry"]["receivers_m"]["data"]).reshape(-1, 3)
    reference = np.asarray(meta["prior"]["reference_si"]["data"]) / .01
    start = np.asarray(meta["prior"]["start_si"]["data"]) / .01
    lengths = np.asarray(meta["prior"]["lengths_m"]["data"])

    def selected(rows):
        _, observed, sd = read_selected_likelihood(handle, rows, SEAL)
        if sd.shape != (len(rows), 1) or np.any(sd <= 0):
            raise ValueError("Expected diagonal positive SD")
        return physical_matrix(points[list(rows)], bounds, meta["inducing_field"]), observed, sd[:, 0]

    a, observed, sd = selected(fit)
    av, ov, sv = selected(validation)

    def objective(model):
        residual = (a @ model - observed) / sd
        pm, gm = penalty(model, reference, volumes, faces, lengths)
        return float(residual @ residual), pm, 2 * a.T @ (residual / sd) + gm

    pd, pm, gradient = objective(q)
    _, _, initial_gradient = objective(start)
    projected = gradient.copy()
    projected[(q == 0) & (gradient > 0)] = 0
    projected[(q == 10) & (gradient < 0)] = 0
    kkt = float(np.max(abs(projected)) / max(1., float(np.max(abs(initial_gradient)))))
    residual = av @ q - ov
    rms = float(np.sqrt(np.mean(residual**2)))
    phi_v = float(np.sum((residual/sv)**2))
    recorded = report["fit"]["objective"]
    score = report["validation"]["production_score"]
    # Independent physical and face arithmetic can differ in floating point.
    checks = {
        "phi_d": bool(np.isclose(pd, recorded["phi_d"], rtol=1e-6, atol=1e-8)),
        "phi_m": bool(np.isclose(pm, recorded["phi_m"], rtol=1e-9, atol=1e-10)),
        "validation_rms": bool(np.isclose(rms, score["residual_rms_nT"], rtol=1e-6, atol=1e-7)),
        "validation_phi_d": bool(np.isclose(phi_v, score["phi_d"], rtol=1e-6, atol=1e-8)),
        # Original M04 L2 terminal policy, magnetic_calibration.TERMINAL.
        "projected_kkt": kkt <= 1e-12,
    }
    return {"schema": "m04-enu1-independent-replay-1", "source_sha256": PINS,
            "replay_sha256": sha(Path(__file__).read_bytes()),
            "versions": {p: importlib.metadata.version(p) for p in ("numpy", "choclo")},
            "model_q_sha256": MODEL_SHA, "geometry_seal": SEAL, "fit_count": len(fit),
            "validation_count": len(validation), "phi_d": pd, "phi_m": pm,
            "normalized_projected_kkt": kkt, "validation_rms_nT": rms,
            "validation_phi_d": phi_v, "checks": checks, "passed": all(checks.values()),
            "outer_tokens_scanned": True, "outer_values_used_for_fit_or_score": False,
            "field_accepted": False, "method_accepted": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    target = args.output.resolve()
    if not target.is_relative_to(Path("E:/_Temp").resolve()) or target.is_relative_to(ROOT):
        parser.error("output must be a new file under E:/_Temp")
    result = replay(args.input)
    payload = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with target.open("xb") as stream:
        stream.write(payload.encode())
    print(json.dumps({"passed": result["passed"], "checks": result["checks"]}))
    sys.exit(0 if result["passed"] else 2)
