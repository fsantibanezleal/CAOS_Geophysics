"""Replay the frozen single-pilot study using explicit dense differences."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import solve

import run_m12_single_pilot_edges as study


def independent(matrix, observed, lam, taus):
    grid = np.arange(256).reshape(16, 16)
    i = np.concatenate((grid[:, :-1].ravel(), grid[:-1, :].ravel()))
    j = np.concatenate((grid[:, 1:].ravel(), grid[1:, :].ravel()))
    d = np.zeros((len(i), 256))
    d[np.arange(len(i)), i] = -1
    d[np.arange(len(i)), j] = 1
    s0 = 1 / study.common.physics.background().ravel()
    b = matrix / 10
    y = (observed - matrix @ s0) / 0.01
    gram = b.T @ b + 0.01 * np.eye(256)
    rhs = b.T @ y

    def physical(q):
        s = s0 + q / 1000
        clipped = np.clip(s, 1 / 4000, 1 / 1400)
        return clipped, float(np.mean(s != clipped))

    base = physical(solve(gram + lam * d.T @ d, rhs, assume_a="pos"))
    outputs = {"baseline": base}
    for arm in study.ARMS[1:]:
        tau = taus.get(arm, taus["single"])
        current = base
        if not np.isinf(tau):
            for _ in range(8 if arm in ("cauchy8", "tv8") else 1):
                gradient = d @ (1000 * (current[0] - s0))
                w = 1 / (1 + (gradient / tau) ** 2)
                if arm == "tv8":
                    w = np.sqrt(w)
                w = np.maximum(0.15, w)
                if arm == "permuted":
                    w = w[np.random.default_rng(130712).permutation(len(w))]
                current = physical(solve(gram + lam * d.T @ (w[:, None] * d), rhs, assume_a="pos"))
        outputs[arm] = current
    return outputs


def verify(directory):
    freeze = json.loads((directory / "freeze.json").read_text(encoding="utf-8"))
    result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    if freeze["sources"] != {p.name: study.common.digest(p) for p in study.SOURCES}:
        raise ValueError("Source identity changed")
    if result["freeze_sha256"] != study.common.digest(directory / "freeze.json"):
        raise ValueError("Freeze identity changed")
    ops = study.common.physics.operators()
    dev = study.cohort("development", ops)
    if study.common.physics.canonical_hash([r for r, _, _ in dev]) != freeze["development_manifest"]:
        raise ValueError("Development identity changed")
    lam, taus, selection = study.select(dev, ops)
    if selection != freeze["selection"]:
        raise ValueError("Development selection changed")
    count = 0
    for name, cohort in result["cohorts"].items():
        cases = study.cohort(name, ops)
        for (record, truth, observed), row in zip(cases, cohort["records"], strict=True):
            if record != row["record"]:
                raise ValueError("Held-out record identity changed")
            matrix = ops[record["layout"]]["oracle"]
            for arm, (s, clip) in independent(matrix, observed, lam, taus).items():
                errors = [np.sqrt(np.mean((1 / s - truth.ravel()) ** 2)),
                          1000 * np.sqrt(np.mean((matrix @ s - observed) ** 2))]
                np.testing.assert_allclose(errors, row["arms"][arm]["errors"], rtol=1e-8, atol=1e-8)
                np.testing.assert_allclose(clip, row["arms"][arm]["clipped_fraction"], rtol=0, atol=0)
            count += 1
        replay = study.evaluate(cases, ops, lam, taus)
        for arm in study.ARMS:
            for key in ("mean_errors", "ratio", "paired_mean_difference", "ratio_ci95", "mean_clipped_fraction"):
                np.testing.assert_allclose(replay["arms"][arm][key], cohort["arms"][arm][key], rtol=1e-8, atol=1e-8)
        for arm in ("cauchy8", "tv8"):
            for key in ("ratio", "ratio_ci95"):
                np.testing.assert_allclose(replay["single_vs_iterative"][arm][key],
                                           cohort["single_vs_iterative"][arm][key], rtol=1e-8, atol=1e-8)
    joint = result["cohorts"]["joint"]
    gates = (all(r < 1 for r in joint["arms"]["single"]["ratio"]),
             all(ci[1] < 1 for ci in joint["arms"]["single"]["ratio_ci95"]),
             all(ci[1] < 1 for c in joint["single_vs_iterative"].values() for ci in c["ratio_ci95"]))
    if gates != tuple(result[k] for k in ("original_joint_mean_gate", "baseline_interval_gate", "iterative_control_gate")):
        raise ValueError("Gate mismatch")
    if result["scientific_acceptance"] is not False:
        raise ValueError("Invalid scientific acceptance")
    return {"status": "verified", "records": count, "result_sha256": study.common.digest(directory / "result.json")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.study), indent=2))
