"""Compute paired uncertainty from the saved M12 box-projection test metrics."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def analyze(path, seed=87123, repetitions=10000):
    raw = path.read_bytes()
    result = json.loads(raw)
    if result.get("protocol") != "m12-box-projection-1" or result.get("fixture"):
        raise ValueError("a full box-projection result is required")
    rows = result["results"]["joint_ood"]["bounded"]["per_record"]
    if len(rows) != 160 or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("joint cohort identities differ")
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(rows), size=(repetitions, len(rows)))
    metrics = {}
    for name, a, b in (("velocity", "learned_velocity_rmse_m_s", "classical_velocity_rmse_m_s"),
                       ("oracle_time", "learned_oracle_rmse_ms", "classical_oracle_rmse_ms")):
        learned, classical = np.array([r[a] for r in rows]), np.array([r[b] for r in rows])
        if not np.isfinite(learned).all() or not np.isfinite(classical).all() or np.any(classical <= 0):
            raise ValueError("invalid paired metrics")
        ratios = learned[indices].mean(axis=1) / classical[indices].mean(axis=1)
        metrics[name] = {"ratio_of_means": float(learned.mean()/classical.mean()),
                         "paired_percentile_95_ci": np.quantile(ratios, [.025, .975]).tolist()}
    return {"schema": "m12-box-paired-analysis-1", "result_sha256": hashlib.sha256(raw).hexdigest(),
            "seed": seed, "bootstrap_repetitions": repetitions, "n": len(rows), "metrics": metrics,
            "interpretation": "Post hoc paired bootstrap over synthetic realizations; excludes model-training uncertainty."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.result), indent=2, allow_nan=False))
