"""Verify the frozen study with an independent dense normal-equation implementation."""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("split_study", ROOT / "scripts/run_m12_split_concordant_edges.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def independent(matrix, observed, lam, tau):
    s0 = 1 / study.physics.background().ravel()
    b = matrix / 10
    y = (observed - matrix @ s0) / 0.01
    grid = np.arange(256).reshape(16, 16)
    i = np.concatenate((grid[:, :-1].ravel(), grid[:-1, :].ravel()))
    j = np.concatenate((grid[:, 1:].ravel(), grid[1:, :].ravel()))
    d = np.zeros((len(i), 256))
    d[np.arange(len(i)), i] = -1
    d[np.arange(len(i)), j] = 1
    ridge = 0.01 * np.eye(256)

    def physical(q):
        s = s0 + q / 1000
        clipped = np.clip(s, 1 / 4000, 1 / 1400)
        return clipped, float(np.mean(s != clipped))

    full = np.linalg.solve(b.T @ b + lam * d.T @ d + ridge, b.T @ y)
    if np.isinf(tau):
        return dict.fromkeys(study.ARMS, physical(full))
    pilots = []
    for offset in (0, 1):
        bh, yh = b[offset::2] * np.sqrt(2), y[offset::2] * np.sqrt(2)
        q = np.linalg.solve(bh.T @ bh + lam * d.T @ d + ridge, bh.T @ yh)
        s, _ = physical(q)
        pilots.append(d @ (1000 * (s - s0)))
    a, c = pilots
    common = np.where(a * c > 0, np.minimum(np.abs(a), np.abs(c)), 0)
    s, _ = physical(full)
    single = np.abs(d @ (1000 * (s - s0)))
    weight = lambda g: np.maximum(0.15, 1 / (1 + (g / tau) ** 2))
    w = weight(common)
    weights = {"concordant": w, "single": weight(single),
               "permuted": w[np.random.default_rng(120712).permutation(len(w))]}
    result = {"baseline": physical(full)}
    for arm, w in weights.items():
        q = np.linalg.solve(b.T @ b + lam * d.T @ (w[:, None] * d) + ridge, b.T @ y)
        result[arm] = physical(q)
    return result


def verify(output):
    freeze = json.loads((output / "freeze.json").read_text(encoding="utf-8"))
    result = json.loads((output / "result.json").read_text(encoding="utf-8"))
    if freeze["sources"] != {p.name: study.digest(p) for p in study.SOURCES}:
        raise ValueError("Study source identity changed")
    if study.digest(output / "freeze.json") != result["freeze_sha256"]:
        raise ValueError("Freeze identity changed")
    ops = study.physics.operators()
    dev = study.cohort("development", ops)
    if study.physics.canonical_hash([r for r, _, _ in dev]) != freeze["development_manifest"]:
        raise ValueError("Development identity changed")
    lam, tau, selection = study.select(dev, ops)
    if selection != freeze["selection"]:
        raise ValueError("Development selection changed")
    count = 0
    for name, cohort in result["cohorts"].items():
        cases = study.cohort(name, ops)
        for (record, truth, observed), row in zip(cases, cohort["records"], strict=True):
            if record != row["record"]:
                raise ValueError("Held-out record identity changed")
            q = ops[record["layout"]]["oracle"]
            for arm, (s, clip) in independent(q, observed, lam, tau).items():
                predicted = 1 / s
                actual = [np.sqrt(np.mean((predicted.reshape(16, 16) - truth) ** 2)),
                          1000 * np.sqrt(np.mean((q @ s - observed) ** 2))]
                saved = row["arms"][arm]
                np.testing.assert_allclose(actual, saved["errors"], rtol=1e-8, atol=1e-8)
                np.testing.assert_allclose(clip, saved["clipped_fraction"], rtol=0, atol=0)
            count += 1
        replay = study.evaluate(cases, ops, lam, tau)
        for arm in study.ARMS:
            for key in ("mean_errors", "ratio", "paired_mean_difference", "ratio_ci95", "mean_clipped_fraction"):
                np.testing.assert_allclose(replay["arms"][arm][key], cohort["arms"][arm][key], rtol=1e-8, atol=1e-8)
    ci = result["cohorts"]["joint"]["arms"]["concordant"]["ratio_ci95"]
    verdict = "supported-bounded-synthetic" if all(x[1] < 1 for x in ci) else "failed-joint-gate"
    if verdict != result["status"] or result["scientific_acceptance"] is not False:
        raise ValueError("Invalid scientific verdict")
    return {"status": "verified", "records": count, "result_sha256": study.digest(output / "result.json"),
            "freeze_sha256": study.digest(output / "freeze.json")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.study), indent=2))
