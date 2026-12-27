"""Summarize frozen paired M12 training results without changing model selection."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def analyze(directory):
    files = {name: (directory / name).read_bytes() for name in ("intent.json", "freeze.json", "result.json", "model.npz")}
    result = json.loads(files["result.json"])
    freeze = json.loads(files["freeze.json"])
    if result["protocol"] != "m12-matched-training-1" or result["fixture"]:
        raise ValueError("A full matched-training experiment is required")
    hashes = {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}
    if hashes["model.npz"] != freeze["checkpoint_sha256"]:
        raise ValueError("Checkpoint hash mismatch")
    rows = result["results"]["joint_ood"]["score"]["per_record"]
    if len(rows) != 160 or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Invalid joint cohort")
    indices = np.random.default_rng(97124).integers(0, len(rows), size=(10000, len(rows)))
    metrics = {}
    for label, a, b in (("velocity", "learned_velocity_rmse_m_s", "classical_velocity_rmse_m_s"),
                         ("oracle_time", "learned_oracle_rmse_ms", "classical_oracle_rmse_ms")):
        x, y = np.asarray([r[a] for r in rows]), np.asarray([r[b] for r in rows])
        if not np.isfinite(x).all() or not np.isfinite(y).all() or np.any(y <= 0):
            raise ValueError("Invalid paired metrics")
        ratios = x[indices].mean(axis=1) / y[indices].mean(axis=1)
        metrics[label] = {"ratio_of_means": float(x.mean()/y.mean()),
                          "paired_percentile_95_ci": np.quantile(ratios, [.025, .975]).tolist()}
    cohorts = {}
    for name, record in result["results"].items():
        cohorts[name] = {key: value for key, value in record["score"].items()
                         if key not in ("per_record", "per_family", "per_acquisition")}
    return {"schema": "geophysics.m12-matched-training-summary/v1", "hashes": hashes,
            "selected_epoch": freeze["epoch"], "lambda": freeze["lambda"], "device": result["device"],
            "supported": result["supported"], "cohorts": cohorts, "joint_bootstrap": metrics,
            "bootstrap": {"seed": 97124, "repetitions": 10000, "unit": "paired realization",
                          "limitation": "Post hoc intervals exclude training uncertainty."}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.directory), indent=2, allow_nan=False))
