"""Measure fixed-face training-noise propagation at ENU1 development locations."""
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
DESIGN_SHA = "497c26821b81e50986ea78a2d99b6e1d8c2b779753d005e2937db072bfd43765"
REPORT_SHA = "41ba1daf24c00f1c101e56410670a8784f3e744f8ab1f59d401963e96fbf5386"
VERTICAL_SHA = "c5e938ce073fd86b9e6c92d7f3c0eba62753656c5a34adb330665afb2a06e1b0"


def geometry_and_models(original, candidate):
    from magnetic_survey import plan_geometry
    from magnetic_survey_json import parse_request

    def pinned(folder, name, digest):
        raw = (folder / name).read_bytes()
        if oracle.sha(raw) != digest:
            raise ValueError(f"Source identity differs for {name}")
        return raw

    handle = parse_request(pinned(original, "request.json", oracle.PINS["request.json"]))
    plan = plan_geometry(handle)
    if plan["identity"]["seal_sha256"] != oracle.SEAL:
        raise ValueError("Geometry seal differs")
    meta = handle.metadata()
    spec = meta["geometry"]["mesh"]
    if (spec["origin_m"]["data"] != list(mesh.ORIGIN)
            or any(spec[f"widths_{axis}_m"]["data"] != list(w) for axis, w in zip("xyz", mesh.WIDTHS))
            or not all(spec["active"]["data"]) or meta["prior"]["lengths_m"]["data"] != mesh.LENGTHS.tolist()):
        raise ValueError("Mesh or prior differs")
    fold = plan["partition"]["folds"][0]
    fit, validation = (tuple(fold[key]["data"]) for key in ("fit_rows", "validation_rows"))
    outer = set(plan["partition"]["outer_rows"]["data"])
    if len(fit) != 144 or len(validation) != 72 or set(fit) & set(validation) or (set(fit) | set(validation)) & outer:
        raise ValueError("Development partition differs")
    design = json.loads(pinned(candidate, "design.json", DESIGN_SHA))
    report = json.loads(pinned(candidate, "report.json", REPORT_SHA))
    if (report["design_sha256"] != DESIGN_SHA or design["geometry_seal"] != oracle.SEAL
            or report["fit_rows"] != list(fit) or report["validation_rows"] != list(validation)):
        raise ValueError("Candidate provenance differs")
    models = {"baseline": np.asarray(json.loads(pinned(original, "model_q.json", oracle.PINS["model_q.json"]))),
              "vertical": np.asarray(json.loads((candidate / "vertical-model.json").read_bytes()))}
    for name, digest in (("baseline", oracle.MODEL_SHA), ("vertical", VERTICAL_SHA)):
        q = models[name]
        if (q.dtype != np.float64 or not np.isfinite(q).all() or np.any((q < 0) | (q > 10))
                or oracle.sha(q.astype("<f8").tobytes()) != digest):
            raise ValueError("Model identity differs")
    points = np.asarray(meta["geometry"]["receivers_m"]["data"]).reshape(-1, 3)
    return meta["inducing_field"], points[list(fit)], points[list(validation)], models


def diagnose(original, candidate):
    sys.path.insert(0, str(ROOT / "data-pipeline"))
    from magnetic_resolution import fixed_face_noise_gain

    field, fit, validation, models = geometry_and_models(original, candidate)
    results = {}
    for name, factors in (("baseline", (1, 1, 1)), ("vertical", (1, 1, 2))):
        q = models[name]
        bounds, volumes, faces = mesh.geometry(factors)
        if len(q) != len(bounds):
            raise ValueError("Model dimension differs")
        a = oracle.physical_matrix(fit, bounds, field) / mesh.SD
        p = oracle.physical_matrix(validation, bounds, field)
        r = mesh.penalty_matrix(volumes, faces)
        free = np.flatnonzero((q > 0) & (q < 10)).astype(np.int64)
        gain = fixed_face_noise_gain(a, p, r.T @ r, mesh.BETA, free)
        sd = gain["prediction_signal_sd"]
        results[name] = {"cells": len(q), "free_cells": len(free), "effective_fit_df": gain["effective_fit_df"],
                         "residual_noise_df": gain["residual_noise_df"],
                         "validation_signal_sd_rms_nT": float(np.sqrt(np.mean(sd**2))),
                         "validation_signal_sd_max_nT": float(np.max(sd)),
                         "validation_signal_sd_by_row_nT": sd.tolist()}
    sources = (Path(__file__), Path(mesh.__file__), Path(oracle.__file__),
               ROOT / "data-pipeline/magnetic_resolution.py")
    return {"schema": "m04-enu1-fixed-face-noise-1", "request_sha256": oracle.PINS["request.json"],
            "geometry_seal": oracle.SEAL, "candidate_report_sha256": REPORT_SHA,
            "model_sha256": {"baseline": oracle.MODEL_SHA, "vertical": VERTICAL_SHA},
            "source_sha256": {p.name: oracle.sha(p.read_bytes()) for p in sources},
            "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "choclo")},
            "beta": mesh.BETA, "sd_nT": mesh.SD,
            "results": results, "validation_values_used": False, "outer_values_used": False,
            "interpretation": "Training noise propagated with fixed active face and beta. Excludes bias, future noise and face changes."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    target = args.output.resolve()
    if not target.is_relative_to(Path("E:/_Temp").resolve()) or target.is_relative_to(ROOT):
        parser.error("output must be a new file under E:/_Temp")
    result = diagnose(args.original, args.candidate)
    mesh.write_once(target, result)
    print(json.dumps({name: {k: v for k, v in row.items() if k != "validation_signal_sd_by_row_nT"}
                      for name, row in result["results"].items()}, indent=2))
