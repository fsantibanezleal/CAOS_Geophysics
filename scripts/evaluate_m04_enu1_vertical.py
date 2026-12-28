"""Evaluate one fixed vertical refinement on ENU1 development rows only."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import experiment_m04_development_mesh as mesh

oracle = mesh.oracle


def development(folder):
    from magnetic_survey import plan_geometry
    from magnetic_survey_json import parse_request
    from magnetic_fit_assembly import read_selected_likelihood

    files = {}
    # The original CSV includes outer values and is deliberately never opened.
    for name in ("request.json", "intent.json", "report.json", "model_q.json"):
        raw = (folder / name).read_bytes()
        if oracle.sha(raw) != oracle.PINS[name]:
            raise ValueError(f"Retained {name} identity differs")
        files[name] = raw
    handle = parse_request(files["request.json"])
    plan = plan_geometry(handle)
    meta = handle.metadata()
    if plan["identity"]["seal_sha256"] != oracle.SEAL or meta["processing"]["quantity"] != "linear_tmi_nT":
        raise ValueError("Unexpected geometry or quantity")
    spec = meta["geometry"]["mesh"]
    if (spec["origin_m"]["data"] != list(mesh.ORIGIN)
            or any(spec[f"widths_{axis}_m"]["data"] != list(w) for axis, w in zip("xyz", mesh.WIDTHS))
            or not all(spec["active"]["data"]) or any(meta["prior"]["reference_si"]["data"])
            or meta["prior"]["lengths_m"]["data"] != mesh.LENGTHS.tolist()):
        raise ValueError("Mesh or prior differs from the fixed comparison")
    fold = plan["partition"]["folds"][0]
    fit, validation = (tuple(fold[key]["data"]) for key in ("fit_rows", "validation_rows"))
    outer = set(plan["partition"]["outer_rows"]["data"])
    intent = json.loads(files["intent.json"])
    if (len(fit) != 144 or len(validation) != 72 or set(fit) & set(validation)
            or (set(fit) | set(validation)) & outer or list(fit) != intent["fit_rows"]
            or list(validation) != intent["validation_rows"] or intent["beta"] != 1.):
        raise ValueError("Development partition differs")
    points = np.asarray(meta["geometry"]["receivers_m"]["data"]).reshape(-1, 3)

    def selected(rows):
        _, observed, sd = read_selected_likelihood(handle, rows, oracle.SEAL)
        if sd.shape != (len(rows), 1) or not np.all(sd == mesh.SD):
            raise ValueError("Expected original diagonal noise SD")
        return points[list(rows)], observed

    train_points, train_y = selected(fit)
    val_points, val_y = selected(validation)
    q = np.asarray(json.loads(files["model_q.json"]), dtype=np.float64)
    if oracle.sha(q.astype("<f8").tobytes()) != oracle.MODEL_SHA:
        raise ValueError("Original model identity differs")
    return meta, train_points, train_y, val_points, val_y, q, fit, validation


def source_hashes():
    return {p.name: oracle.sha(p.read_bytes()) for p in
            (Path(__file__), Path(mesh.__file__), Path(oracle.__file__))}


def evaluate(meta, points, observed, val_points, val_y, q, factors):
    from magnetic_forward import ENGINE, FRAME, forward_magnetic

    bounds, volumes, faces = mesh.geometry(factors)
    if q.shape != (len(bounds),) or not np.isfinite(q).all() or np.any((q < 0) | (q > 10)):
        raise ValueError("Invalid model")
    field = meta["inducing_field"]
    a = oracle.physical_matrix(points, bounds, field)
    av = oracle.physical_matrix(val_points, bounds, field)
    pm, gm = oracle.penalty(q, np.zeros_like(q), volumes, faces, mesh.LENGTHS)
    residual = (a @ q-observed) / mesh.SD
    gradient = 2*a.T@(residual/mesh.SD) + gm
    projected = gradient.copy()
    projected[(q == 0) & (gradient > 0)] = 0
    projected[(q == 10) & (gradient < 0)] = 0
    kkt = float(np.max(abs(projected))/max(1., float(np.max(abs(2*a.T@observed/mesh.SD**2)))))
    widths = [np.repeat(np.asarray(w)/f, f) for w, f in zip(mesh.WIDTHS, factors)]
    all_points = np.vstack((points, val_points))
    request = {"schema": "magnetic-prism-forward-request-1", "engine": ENGINE, "frame": dict(FRAME),
               "mesh": {"origin_m": np.array(mesh.ORIGIN), "hx_m": widths[0], "hy_m": widths[1],
                        "hz_m": widths[2], "active": np.ones(len(q), dtype=bool)},
               "receivers_m": all_points, "susceptibility_si": .01*q,
               "inducing_field": {"amplitude_nt": field["F_nT"], "inclination_deg": field["I_deg"],
                                  "declination_deg": field["D_deg"]}}
    production = forward_magnetic(request)["linear_tmi_nt"]
    direct = np.r_[a@q, av@q]
    difference = float(np.max(abs(production-direct)))
    val_residual = val_y-production[len(points):]
    return {"cells": len(q), "model_sha256": oracle.sha(q.astype("<f8").tobytes()),
            "train_rms_nT": mesh_rms(observed-production[:len(points)]),
            "validation_rms_nT": mesh_rms(val_residual),
            "validation_phi_d": float(np.sum((val_residual/mesh.SD)**2)),
            "phi_d": float(residual@residual), "phi_m": pm, "normalized_projected_kkt": kkt,
            "max_forward_difference_nT": difference, "kkt_pass": kkt <= 1e-12,
            "forward_pass": difference <= 1e-7}


def mesh_rms(values):
    return float(np.sqrt(np.mean(values**2)))


def run(source, output):
    output = output.resolve()
    if not output.is_relative_to(Path("E:/_Temp").resolve()) or output.is_relative_to(ROOT):
        raise ValueError("Output must be a new directory under E:/_Temp")
    output.mkdir(parents=True, exist_ok=False)
    design = {"schema": "m04-enu1-vertical-design-1", "source_sha256": source_hashes(),
              "original_request_sha256": oracle.PINS["request.json"], "geometry_seal": oracle.SEAL,
              "original_model_sha256": oracle.MODEL_SHA, "factors": [1, 1, 2], "beta": 1.,
              "sd_nT": mesh.SD, "lengths_m": mesh.LENGTHS.tolist(), "bounds_q": [0., 10.],
              "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "choclo", "simpeg")},
              "outer_scored": False}
    mesh.write_once(output / "design.json", design)
    meta, points, y, vp, vy, baseline, fit, valid = development(source)
    bounds, volumes, faces = mesh.geometry((1, 1, 2))
    a = oracle.physical_matrix(points, bounds, meta["inducing_field"])
    q, certificate = mesh.fit_l2(a, y, mesh.penalty_matrix(volumes, faces))
    mesh.write_once(output / "vertical-model.json", q.tolist())
    results = {name: evaluate(meta, points, y, vp, vy, model, factors)
               for name, model, factors in (("baseline", baseline, (1, 1, 1)), ("vertical", q, (1, 1, 2)))}
    report = {"schema": "m04-enu1-vertical-result-1", "design_sha256": oracle.sha((output/"design.json").read_bytes()),
              "fit_rows": list(fit), "validation_rows": list(valid), "solver": certificate, "results": results,
              "passed_numerical_checks": certificate["certified"] and all(
                  r["kkt_pass"] and r["forward_pass"] for r in results.values()),
              "outer_scored": False, "method_accepted": False}
    mesh.write_once(output / "report.json", report)
    return report


def audit(source, output):
    design = json.loads((output/"design.json").read_bytes())
    report = json.loads((output/"report.json").read_bytes())
    if (design["source_sha256"] != source_hashes()
            or oracle.sha((output/"design.json").read_bytes()) != report["design_sha256"]):
        raise ValueError("Design identity differs")
    meta, points, y, vp, vy, baseline, fit, valid = development(source)
    q = np.asarray(json.loads((output/"vertical-model.json").read_bytes()), dtype=np.float64)
    if list(fit) != report["fit_rows"] or list(valid) != report["validation_rows"]:
        raise ValueError("Partition differs")
    results = {name: evaluate(meta, points, y, vp, vy, model, factors)
               for name, model, factors in (("baseline", baseline, (1, 1, 1)), ("vertical", q, (1, 1, 2)))}
    checks = {name: result == report["results"][name] and result["kkt_pass"] and result["forward_pass"]
              for name, result in results.items()}
    return {"schema": "m04-enu1-vertical-audit-1", "report_sha256": oracle.sha((output/"report.json").read_bytes()),
            "source_sha256": oracle.sha(Path(__file__).read_bytes()), "checks": checks,
            "passed": all(checks.values()), "outer_scored": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Retained ENU1 fold directory")
    parser.add_argument("--output", type=Path, required=True, help="New directory under E:/_Temp")
    parser.add_argument("--audit", action="store_true", help="Replay the saved result without fitting")
    args = parser.parse_args()
    if args.audit:
        result = audit(args.input, args.output)
        print(json.dumps(result, indent=2))
        sys.exit(0 if result["passed"] else 2)
    result = run(args.input, args.output)
    print(json.dumps(result["results"], indent=2))
    sys.exit(0 if result["passed_numerical_checks"] else 2)
