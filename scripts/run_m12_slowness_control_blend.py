"""Run the preregistered bounded slowness-control pilot in a new external directory."""
import argparse
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy

import run_m12_split_concordant_edges as common
from velocity_single_pilot_edges import predict
from velocity_split_concordant_edges import Inverse

ROOT = common.ROOT
PROTOCOL = ROOT / "docs/design/features/m12-velocity-validation/slowness-control-blend-protocol.md"
SOURCES = [Path(__file__), Path(common.__file__), Path(common.physics.__file__),
           ROOT / "data-pipeline/velocity_single_pilot_edges.py",
           ROOT / "data-pipeline/velocity_split_concordant_edges.py", PROTOCOL]
ALPHAS = tuple(i / 10 for i in range(11))
SPLITS = {"development": (64, 1507001, common.physics.TRAIN_FAMILIES, ("A", "B")),
          "pilot": (48, 1517001, common.physics.TEST_FAMILIES, ("C",)),
          "reserved": (128, 1527001, common.physics.TEST_FAMILIES, ("C",))}
CONTROLS = ("baseline", "single", "cauchy8", "tv8")


def blend(cauchy, single, alpha):
    a, b = np.asarray(cauchy), np.asarray(single)
    if not 0 <= alpha <= 1 or a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all() or np.any(a <= 0) or np.any(b <= 0):
        raise ValueError("Invalid bounded velocity blend")
    return 1 / ((1 - alpha) / a + alpha / b)


def cases(name, ops):
    n, start, families, layouts = SPLITS[name]
    for i in range(n):
        seed, family = start + i, families[i % len(families)]
        layout = layouts[(i // len(families)) % len(layouts)]
        rng = np.random.default_rng(seed)
        truth = common.physics.velocity_family(family, rng).astype(np.float64)
        q = ops[layout]["oracle"]
        picks = q @ (1 / truth.ravel()) + rng.normal(0, common.physics.NOISE_S, q.shape[0])
        record = {"seed": seed, "family": family, "layout": layout,
                  "velocity_sha256": common.physics.sha256_bytes(truth.astype("<f4").tobytes()),
                  "picks_sha256": common.physics.sha256_bytes(picks.astype("<f8").tobytes())}
        yield record, truth, picks, q


def controls(inv, picks):
    return {arm: predict(inv, picks, tau, arm) for arm, tau in
            (("baseline", float("inf")), ("single", .0125), ("cauchy8", .05), ("tv8", .025))}


def select_alpha(scores):
    base = np.array(scores["0.0"])
    eligible = [a for a in ALPHAS if a > 0 and scores[str(a)][0] <= base[0] and scores[str(a)][1] < base[1]]
    return min(eligible, key=lambda a: (scores[str(a)][1], a)) if eligible else 0.0


def run(output):
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("Use a new external output directory")
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    sources = {p.name: common.digest(p) for p in SOURCES}
    ops = common.physics.operators()
    inv = {k: Inverse(v["oracle"], 100) for k, v in ops.items()}
    dev, manifests = {str(a): [] for a in ALPHAS}, []
    for record, truth, picks, q in cases("development", ops):
        manifests.append(record)
        arms = controls(inv[record["layout"]], picks)
        for a in ALPHAS:
            v = blend(arms["cauchy8"][0], arms["single"][0], a)
            dev[str(a)].append(common.errors(truth, picks, v, q))
    scores = {k: np.mean(v, axis=0).tolist() for k, v in dev.items()}
    alpha = select_alpha(scores)
    freeze = {"schema": "geophysics.m12-slowness-control-freeze/v1", "sources": sources,
              "splits": SPLITS, "development_manifest": common.physics.canonical_hash(manifests),
              "development_scores": scores, "alpha": alpha,
              "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}}
    common.write_once(output / "freeze.json", freeze)
    rows = []
    if alpha > 0:
        for record, truth, picks, q in cases("pilot", ops):
            arms = controls(inv[record["layout"]], picks)
            v = blend(arms["cauchy8"][0], arms["single"][0], alpha)
            result = {k: {"errors": common.errors(truth, picks, val, q), "clipped_fraction": clip}
                      for k, (val, clip) in arms.items()}
            result["blend"] = {"errors": common.errors(truth, picks, v, q), "clipped_fraction": None}
            rows.append({"record": record, "arms": result})
    comparisons = {}
    if rows:
        values = {a: np.array([r["arms"][a]["errors"] for r in rows]) for a in (*CONTROLS, "blend")}
        for a in CONTROLS:
            x, y = values["blend"], values[a]
            comparisons[a] = {"ratio": (x.mean(axis=0) / y.mean(axis=0)).tolist(),
                              "ci95": [common.interval(x[:, j], y[:, j]) for j in range(2)]}
        means = {a: v.mean(axis=0).tolist() for a, v in values.items()}
    else:
        means = {}
    gate = bool(rows) and all(all(r < 1 for r in comparisons[a]["ratio"]) and
                              all(ci[1] < 1 for ci in comparisons[a]["ci95"]) for a in ("baseline", "cauchy8"))
    result = {"schema": "geophysics.m12-slowness-control-pilot/v1", "freeze_sha256": common.digest(output / "freeze.json"),
              "alpha": alpha, "pilot_opened": bool(rows), "metric_order": ["velocity_rmse_m_s", "noisy_q_time_rmse_ms"],
              "means": means, "comparisons": comparisons, "pilot_gate": gate, "confirmation_opened": False,
              "scientific_acceptance": False, "records": rows, "wall_seconds": time.perf_counter() - start}
    common.write_once(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output.resolve())
    print(json.dumps({k: result[k] for k in ("alpha", "pilot_opened", "pilot_gate", "comparisons", "wall_seconds")}, indent=2))
