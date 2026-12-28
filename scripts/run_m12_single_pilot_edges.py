"""Run the preregistered single-pilot M12 study into a new external directory."""
import argparse
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_m12_split_concordant_edges as common
from velocity_single_pilot_edges import ARMS, TAUS, predict
from velocity_split_concordant_edges import Inverse

ROOT = common.ROOT
PROTOCOL = ROOT / "docs/design/features/m12-velocity-validation/single-pilot-edges-protocol.md"
SOURCES = [Path(__file__), Path(__import__("velocity_single_pilot_edges").__file__),
           Path(__import__("velocity_split_concordant_edges").__file__),
           Path(common.__file__), Path(common.physics.__file__), PROTOCOL]
SPLITS = {
    "development": (160, 1307001, common.physics.TRAIN_FAMILIES, ("A", "B")),
    "id": (160, 1317001, common.physics.TRAIN_FAMILIES, ("A", "B")),
    "family": (80, 1327001, common.physics.TEST_FAMILIES, ("A", "B")),
    "acquisition": (80, 1337001, common.physics.TRAIN_FAMILIES, ("C",)),
    "joint": (160, 1347001, common.physics.TEST_FAMILIES, ("C",)),
}
TUNED = ("single", "cauchy8", "tv8")


def cohort(name, ops):
    count, base, families, layouts = SPLITS[name]
    cases = []
    for i in range(count):
        seed = base + i
        family = families[i % len(families)]
        layout = layouts[(i // len(families)) % len(layouts)]
        rng = np.random.default_rng(seed)
        truth = common.physics.velocity_family(family, rng).astype(np.float64)
        clean = ops[layout]["oracle"] @ (1 / truth.ravel())
        observed = clean + rng.normal(0, common.physics.NOISE_S, len(clean))
        record = {"seed": seed, "family": family, "layout": layout,
                  "velocity_sha256": common.physics.sha256_bytes(truth.astype("<f4").tobytes()),
                  "picks_sha256": common.physics.sha256_bytes(observed.astype("<f8").tobytes())}
        cases.append((record, truth, observed))
    return cases


def select(dev, ops):
    candidates, inverses = {}, {}
    for lam in common.physics.CLASSICAL_LAMBDAS:
        inv = {k: Inverse(ops[k]["oracle"], lam) for k in ("A", "B")}
        values = []
        for rec, truth, picks in dev:
            layout = rec["layout"]
            v, _ = predict(inv[layout], picks, float("inf"), "baseline")
            values.append(common.errors(truth, picks, v, ops[layout]["oracle"]))
        candidates[str(lam)] = np.mean(values, axis=0).tolist()
        inverses[lam] = inv
    lam = min(common.physics.CLASSICAL_LAMBDAS, key=lambda x: (candidates[str(x)][0], x))
    inv = inverses[lam]
    scores, taus = {}, {}
    for arm in TUNED:
        scores[arm] = {}
        for tau in TAUS:
            values = []
            for rec, truth, picks in dev:
                layout = rec["layout"]
                v, _ = predict(inv[layout], picks, tau, arm)
                values.append(common.errors(truth, picks, v, ops[layout]["oracle"]))
            scores[arm][str(tau)] = np.mean(values, axis=0).tolist()
        base = np.array(scores[arm]["inf"])
        eligible = [t for t in TAUS if np.all(np.array(scores[arm][str(t)]) < base)]
        taus[arm] = min(eligible, key=lambda t: (np.mean(np.array(scores[arm][str(t)]) / base), -t)) if eligible else float("inf")
    return lam, taus, {"lambda": lam, "lambda_scores": candidates,
                       "tau": {a: str(t) for a, t in taus.items()}, "tau_scores": scores}


def evaluate(cases, ops, lam, taus):
    inv = {k: Inverse(v["oracle"], lam) for k, v in ops.items()}
    rows = []
    for rec, truth, picks in cases:
        layout = rec["layout"]
        row = {"record": rec, "arms": {}}
        for arm in ARMS:
            tau = taus.get(arm, taus["single"])
            v, clip = predict(inv[layout], picks, tau, arm)
            row["arms"][arm] = {"errors": common.errors(truth, picks, v, ops[layout]["oracle"]),
                                "clipped_fraction": clip}
        rows.append(row)
    values = {a: np.array([r["arms"][a]["errors"] for r in rows]) for a in ARMS}
    base = values["baseline"]
    summary = {}
    for arm in ARMS:
        v = values[arm]
        summary[arm] = {"mean_errors": v.mean(axis=0).tolist(),
                        "ratio": (v.mean(axis=0) / base.mean(axis=0)).tolist(),
                        "paired_mean_difference": (v - base).mean(axis=0).tolist(),
                        "ratio_ci95": [common.interval(v[:, j], base[:, j]) for j in range(2)],
                        "mean_clipped_fraction": float(np.mean([r["arms"][arm]["clipped_fraction"] for r in rows]))}
    controls = {}
    for arm in ("cauchy8", "tv8"):
        a, b = values["single"], values[arm]
        controls[arm] = {"ratio": (a.mean(axis=0) / b.mean(axis=0)).tolist(),
                         "ratio_ci95": [common.interval(a[:, j], b[:, j]) for j in range(2)]}
    families = {}
    for family in sorted({r["record"]["family"] for r in rows}):
        mask = np.array([r["record"]["family"] == family for r in rows])
        families[family] = {a: values[a][mask].mean(axis=0).tolist() for a in ARMS}
    return {"count": len(rows), "arms": summary, "single_vs_iterative": controls,
            "families": families, "records": rows, "failures": 0,
            "manifest_sha256": common.physics.canonical_hash([r["record"] for r in rows])}


def run(output):
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("Use a new external output directory")
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    sources = {p.name: common.digest(p) for p in SOURCES}
    ops = common.physics.operators()
    dev = cohort("development", ops)
    lam, taus, selection = select(dev, ops)
    freeze = {"schema": "geophysics.m12-single-pilot-freeze/v1", "sources": sources,
              "selection": selection, "splits": SPLITS,
              "development_manifest": common.physics.canonical_hash([r for r, _, _ in dev]),
              "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}}
    common.write_once(output / "freeze.json", freeze)
    cohorts = {name: evaluate(cohort(name, ops), ops, lam, taus) for name in ("id", "family", "acquisition", "joint")}
    joint = cohorts["joint"]
    single = joint["arms"]["single"]
    baseline_gate = all(ci[1] < 1 for ci in single["ratio_ci95"])
    mechanism_gate = all(ci[1] < 1 for c in joint["single_vs_iterative"].values() for ci in c["ratio_ci95"])
    result = {"schema": "geophysics.m12-single-pilot-result/v1", "freeze_sha256": common.digest(output / "freeze.json"),
              "metric_order": ["velocity_rmse_m_s", "noisy_q_time_rmse_ms"],
              "original_joint_mean_gate": all(r < 1 for r in single["ratio"]),
              "baseline_interval_gate": baseline_gate, "iterative_control_gate": mechanism_gate,
              "scientific_acceptance": False, "cohorts": cohorts, "wall_seconds": time.perf_counter() - start}
    common.write_once(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output.resolve())
    print(json.dumps({k: result[k] for k in ("original_joint_mean_gate", "baseline_interval_gate",
          "iterative_control_gate", "wall_seconds")}, indent=2))
