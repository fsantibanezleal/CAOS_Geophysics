"""Summarize a frozen M12 run without selecting or fitting parameters."""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("split_study", ROOT / "scripts/run_m12_split_concordant_edges.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def report(directory):
    freeze = json.loads((directory / "freeze.json").read_text(encoding="utf-8"))
    result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    if study.digest(directory / "freeze.json") != result["freeze_sha256"]:
        raise ValueError("Freeze hash mismatch")
    joint = result["cohorts"]["joint"]["records"]
    concordant = np.array([r["arms"]["concordant"]["errors"] for r in joint])
    posthoc = {}
    for arm in ("single", "permuted"):
        control = np.array([r["arms"][arm]["errors"] for r in joint])
        posthoc[arm] = {
            "concordant_to_control_ratio": (concordant.mean(axis=0) / control.mean(axis=0)).tolist(),
            "ratio_ci95": [study.interval(concordant[:, j], control[:, j]) for j in range(2)]}
    return {"schema": "geophysics.m12-split-concordant-summary/v1",
            "result_sha256": study.digest(directory / "result.json"),
            "freeze_sha256": result["freeze_sha256"], "freeze": freeze,
            "status": result["status"], "scientific_acceptance": False,
            "metric_order": result["metric_order"], "wall_seconds": result["wall_seconds"],
            "cohorts": {name: {k: v for k, v in cohort.items() if k != "records"}
                        for name, cohort in result["cohorts"].items()},
            "posthoc_joint_control_comparison": posthoc,
            "interpretation": "Baseline gate is separate from evidence for the split-concordance mechanism."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(report(args.study), indent=2, allow_nan=False))
