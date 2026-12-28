"""Run or replay the preregistered M12 split-concordant edge study."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import velocity_validation as physics
from velocity_split_concordant_edges import Inverse, TAUS

PROTOCOL = ROOT / "docs/design/features/m12-velocity-validation/split-concordant-edges-protocol.md"
SOURCES = [Path(__file__), Path(physics.__file__),
           ROOT / "data-pipeline/velocity_split_concordant_edges.py", PROTOCOL]
SPLITS = {
    "development": (160, 1207001, physics.TRAIN_FAMILIES, ("A", "B")),
    "id": (160, 1217001, physics.TRAIN_FAMILIES, ("A", "B")),
    "family": (80, 1227001, physics.TEST_FAMILIES, ("A", "B")),
    "acquisition": (80, 1237001, physics.TRAIN_FAMILIES, ("C",)),
    "joint": (160, 1247001, physics.TEST_FAMILIES, ("C",)),
}
ARMS = ("baseline", "concordant", "single", "permuted")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_once(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.write("\n")


def cohort(name, ops):
    count, base, families, layouts = SPLITS[name]
    cases = []
    for i in range(count):
        seed = base + i
        family = families[i % len(families)]
        layout = layouts[(i // len(families)) % len(layouts)]
        rng = np.random.default_rng(seed)
        velocity = physics.velocity_family(family, rng).astype(np.float64)
        clean = ops[layout]["oracle"] @ (1 / velocity.ravel())
        observed = clean + rng.normal(0, physics.NOISE_S, len(clean))
        record = {"seed": seed, "family": family, "layout": layout,
                  "velocity_sha256": physics.sha256_bytes(velocity.astype("<f4").tobytes()),
                  "picks_sha256": physics.sha256_bytes(observed.astype("<f8").tobytes())}
        cases.append((record, velocity, observed))
    return cases


def errors(velocity, observed, estimate, q):
    return [float(np.sqrt(np.mean((estimate - velocity) ** 2))),
            float(1000 * np.sqrt(np.mean((q @ (1 / estimate.ravel()) - observed) ** 2)))]


def select(dev, ops):
    inverses = {}
    scores = {}
    for lam in physics.CLASSICAL_LAMBDAS:
        inv = {k: Inverse(ops[k]["oracle"], lam) for k in ("A", "B")}
        values = []
        for rec, truth, picks in dev:
            layout = rec["layout"]
            estimate, _ = inv[layout].predict(picks, float("inf"), "baseline")
            values.append(errors(truth, picks, estimate, ops[layout]["oracle"]))
        scores[str(lam)] = np.mean(values, axis=0).tolist()
        inverses[lam] = inv
    lam = min(physics.CLASSICAL_LAMBDAS, key=lambda x: (scores[str(x)][0], x))
    inv = inverses[lam]
    tau_scores = {}
    for tau in TAUS:
        values = []
        for rec, truth, picks in dev:
            layout = rec["layout"]
            estimate, _ = inv[layout].predict(picks, tau)
            values.append(errors(truth, picks, estimate, ops[layout]["oracle"]))
        tau_scores[str(tau)] = np.mean(values, axis=0).tolist()
    base = np.array(tau_scores["inf"])
    eligible = [t for t in TAUS if np.all(np.array(tau_scores[str(t)]) < base)]
    tau = min(eligible, key=lambda t: (np.mean(np.array(tau_scores[str(t)]) / base), -t)) if eligible else float("inf")
    return lam, tau, {"lambda_scores": scores, "tau_scores": tau_scores,
                      "lambda": lam, "tau": str(tau)}


def interval(a, b):
    rng = np.random.default_rng(61212026)
    ratios = []
    for _ in range(20):
        ids = rng.integers(0, len(a), size=(1000, len(a)))
        ratios.extend((a[ids].mean(axis=1) / b[ids].mean(axis=1)).tolist())
    return np.quantile(ratios, [0.025, 0.975]).tolist()


def evaluate(cases, ops, lam, tau):
    inv = {k: Inverse(v["oracle"], lam) for k, v in ops.items()}
    rows = []
    for rec, truth, picks in cases:
        layout = rec["layout"]
        row = {"record": rec, "arms": {}}
        for arm in ARMS:
            estimate, clipped = inv[layout].predict(picks, tau, arm)
            row["arms"][arm] = {"errors": errors(truth, picks, estimate, ops[layout]["oracle"]),
                                "clipped_fraction": clipped}
        rows.append(row)
    values = {arm: np.array([r["arms"][arm]["errors"] for r in rows]) for arm in ARMS}
    baseline = values["baseline"]
    summary = {}
    for arm in ARMS:
        v = values[arm]
        summary[arm] = {"mean_errors": v.mean(axis=0).tolist(),
                        "ratio": (v.mean(axis=0) / baseline.mean(axis=0)).tolist(),
                        "paired_mean_difference": (v - baseline).mean(axis=0).tolist(),
                        "ratio_ci95": [interval(v[:, j], baseline[:, j]) for j in range(2)],
                        "mean_clipped_fraction": float(np.mean([r["arms"][arm]["clipped_fraction"] for r in rows]))}
    families = {}
    for family in sorted({r["record"]["family"] for r in rows}):
        mask = np.array([r["record"]["family"] == family for r in rows])
        families[family] = {arm: values[arm][mask].mean(axis=0).tolist() for arm in ARMS}
    return {"count": len(rows), "arms": summary, "families": families, "records": rows,
            "failures": 0, "manifest_sha256": physics.canonical_hash([r["record"] for r in rows])}


def run(output):
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("Use an external output directory")
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    hashes = {p.name: digest(p) for p in SOURCES}
    ops = physics.operators()
    dev = cohort("development", ops)
    lam, tau, selection = select(dev, ops)
    freeze = {"schema": "geophysics.m12-split-concordant-freeze/v1",
              "sources": hashes, "selection": selection,
              "development_manifest": physics.canonical_hash([r for r, _, _ in dev]),
              "splits": SPLITS, "versions": {"python": platform.python_version(),
                  "numpy": np.__version__, "scipy": scipy.__version__}}
    write_once(output / "freeze.json", freeze)
    results = {}
    for name in ("id", "family", "acquisition", "joint"):
        results[name] = evaluate(cohort(name, ops), ops, lam, tau)
    ci = results["joint"]["arms"]["concordant"]["ratio_ci95"]
    result = {"schema": "geophysics.m12-split-concordant-result/v1",
              "freeze_sha256": digest(output / "freeze.json"),
              "status": "supported-bounded-synthetic" if all(x[1] < 1 for x in ci) else "failed-joint-gate",
              "scientific_acceptance": False, "metric_order": ["velocity_rmse_m_s", "noisy_q_time_rmse_ms"],
              "cohorts": results, "wall_seconds": time.perf_counter() - start}
    write_once(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output.resolve())
    print(json.dumps({"status": result["status"], "wall_seconds": result["wall_seconds"],
                      "joint": result["cohorts"]["joint"]["arms"]["concordant"]}, indent=2))


if __name__ == "__main__":
    main()
