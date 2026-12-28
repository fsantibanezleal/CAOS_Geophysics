"""Run one predeclared production L2 development fold on authored ENU1 data."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
sys.path.insert(0, str(ROOT / "scripts"))
import generate_m04_enu_acquisitions as generator

CASE = "induced"
QUANTITY = "linear_tmi_nT"
FOLD = 0
BETA = 1.0
WALL_SECONDS = 120.0


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def plain(value):
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, np.generic):
        return plain(value.item())
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    if value is None or type(value) in (str, int, float, bool):
        return value
    raise TypeError(f"unsupported receipt value {type(value).__name__}")


def write_once(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def partition_rows(plan):
    fold = plan["partition"]["folds"][FOLD]
    fit = tuple(fold["fit_rows"]["data"])
    validation = tuple(fold["validation_rows"]["data"])
    outer = set(plan["partition"]["outer_rows"]["data"])
    if (not fit or not validation or tuple(sorted(set(fit))) != fit
            or tuple(sorted(set(validation))) != validation or set(fit) & set(validation)
            or set(fit) & outer or set(validation) & outer):
        raise ValueError("invalid or overlapping development partition")
    return fit, validation


def zero_baseline(handle, plan, validation):
    from magnetic_fit_assembly import read_selected_likelihood
    from magnetic_likelihood import GaussianWhitener
    # This harness fixes scalar linear TMI, so receiver and scalar indices agree.
    document, observed, noise = read_selected_likelihood(
        handle, validation, plan["identity"]["seal_sha256"])
    if document["processing"]["quantity"] != QUANTITY or document["noise"]["kind"] != "diagonal_sd":
        raise ValueError("expected scalar linear TMI with diagonal noise")
    whitener = GaussianWhitener("diagonal_sd", noise, np.arange(len(observed), dtype=np.int64))
    phi = whitener.squared_norm(observed)
    return {"observation_count": len(observed), "phi_d": phi,
            "mean_standardized_quadratic": phi/len(observed),
            "residual_rms_nT": float(np.sqrt(np.mean(observed**2))),
            "noise_sd_min_nT": float(np.min(noise)), "noise_sd_max_nT": float(np.max(noise))}


def check_fit(result, plan, fit, raw):
    from magnetic_calibration import TERMINAL
    if (result["fold_index"] != FOLD or result["beta"] != BETA or tuple(result["fit_rows"]) != fit
            or result["geometry_seal_sha256"] != plan["identity"]["seal_sha256"]
            or result["source_inventory"]["survey_request_sha256"] != sha(raw)
            or result["source_inventory_sha256"] != sha(canonical(result["source_inventory"]))):
        raise ValueError("fit identity differs from the predeclared request")
    audits = result.get("terminal_audits", ())
    return bool(result["status"] == "converged" and audits and audits[-1].get("passed") is True
                and result["normalized_projected_kkt_inf"] is not None
                and result["normalized_projected_kkt_inf"] <= TERMINAL.required_kkt_normalized)


def run(output):
    from magnetic_survey import plan_geometry
    from magnetic_survey_json import parse_request
    from magnetic_calibration import fit_l2_fold
    from magnetic_fold_score import model_q_sha256, score_magnetic_validation_fold

    output = Path(output).resolve()
    if not output.is_relative_to(Path("E:/_Temp").resolve()) or output.is_relative_to(ROOT):
        raise ValueError("output must be a new directory under E:/_Temp outside the checkout")
    output.mkdir(parents=True, exist_ok=False)
    doc, original, truth = generator.request(CASE, QUANTITY)
    raw = canonical(doc)
    write_once(output / "request.json", raw)
    write_once(output / "original.csv", original)
    (output / "truth").mkdir()
    write_once(output / "truth" / "truth.json", canonical(truth))
    del truth, doc
    handle = parse_request(raw)
    plan = plan_geometry(handle)
    fit, validation = partition_rows(plan)
    source_paths = (Path(__file__).resolve(), Path(generator.__file__).resolve())
    intent = {"schema": "m04-enu1-l2-intent-1", "case": CASE, "quantity": QUANTITY,
              "fold": FOLD, "beta": BETA, "wall_seconds": WALL_SECONDS,
              "request_sha256": sha(raw), "original_sha256": sha(original),
              "geometry_seal_sha256": plan["identity"]["seal_sha256"],
              "fit_rows": fit, "validation_rows": validation,
              "source_sha256": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in source_paths},
              "git_head": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], check=True,
                                         capture_output=True, text=True).stdout.strip(),
              "versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "choclo", "simpeg", "geoana")},
              "claims": {"outer_evaluated": False, "field_accepted": False, "method_accepted": False}}
    write_once(output / "intent.json", canonical(intent))
    report = {"schema": "m04-enu1-l2-report-1", "intent_sha256": sha(canonical(intent)),
              "claims": intent["claims"], "validation": None}
    try:
        result = fit_l2_fold(raw, FOLD, BETA, wall_seconds=WALL_SECONDS)
        certified = check_fit(result, plan, fit, raw)
        report["fit"] = {key: plain(result.get(key)) for key in (
            "status", "reason", "beta", "fold_index", "geometry_seal_sha256", "source_inventory",
            "source_inventory_sha256", "allocation", "allocation_plan_sha256", "objective",
            "normalized_projected_kkt_inf", "iterations", "elapsed_seconds", "terminal_audits",
            "conditioning_attempts")}
        report["fit"]["certificate_valid"] = certified
        if certified:
            model = result["model_q"]
            model_hash = model_q_sha256(model)
            write_once(output / "model_q.json", canonical(model.tolist()))
            score = score_magnetic_validation_fold(handle, FOLD, model, model_hash)
            baseline = zero_baseline(handle, plan, validation)
            report["validation"] = {"production_score": score, "zero_baseline": baseline,
                "model_q_sha256": model_hash,
                "rms_ratio_to_zero": score["residual_rms_nT"]/baseline["residual_rms_nT"]
                if baseline["residual_rms_nT"] > 0 else None,
                "rms_in_noise_sd": score["residual_rms_nT"]/baseline["noise_sd_min_nT"]}
        report["status"] = "scored_development_fold" if certified else "fit_not_certified"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = {"type": type(error).__name__, "message": str(error)[:512]}
    write_once(output / "report.json", canonical(report))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = run(args.output)
    print(json.dumps({"status": report["status"], "validation": report["validation"]}, allow_nan=False))
    if report["status"] != "scored_development_fold":
        sys.exit(2)
