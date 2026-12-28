"""Run the preregistered, bounded M12 stationarity study outside the repository."""
import argparse
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy

import run_m12_split_concordant_edges as common
from velocity_cauchy_stationarity import solve, diagnostics
from velocity_single_pilot_edges import predict
from velocity_split_concordant_edges import Inverse

ROOT = common.ROOT
PROTOCOL = ROOT / "docs/design/features/m12-velocity-validation/cauchy-stationarity-protocol.md"
SOURCES = [Path(__file__), Path(common.__file__), Path(common.physics.__file__), PROTOCOL,
           ROOT / "data-pipeline/velocity_cauchy_stationarity.py",
           ROOT / "data-pipeline/velocity_single_pilot_edges.py",
           ROOT / "data-pipeline/velocity_split_concordant_edges.py"]
SPLITS = {"development": (48, 1607001, common.physics.TRAIN_FAMILIES, ("A", "B")),
          "pilot": (48, 1617001, common.physics.TEST_FAMILIES, ("C",)),
          "reserved": (128, 1627001, common.physics.TEST_FAMILIES, ("C",))}
CONTROLS = {"quadratic": (float("inf"), "baseline"), "single": (.0125, "single"),
            "cauchy8": (.05, "cauchy8"), "tv8": (.025, "tv8")}


def cases(name, ops):
    if name not in ("development", "pilot"):
        raise ValueError("Confirmation is sealed")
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


def operator_report(q):
    singular = np.linalg.svd(q, compute_uv=False)
    tol = max(q.shape) * np.finfo(np.float64).eps * singular[0]
    rank = int(np.sum(singular > tol))
    return {"shape": list(q.shape), "rank": rank, "nullity": q.shape[1] - rank,
            "rank_tolerance": float(tol), "singular_values": singular.tolist()}


def evaluate(name, ops):
    invs = {k: Inverse(v["oracle"], 100) for k, v in ops.items()}
    rows = []
    for record, truth, picks, q in cases(name, ops):
        inv = invs[record["layout"]]
        y = inv._rhs(picks)
        arms = {}
        for arm, (tau, kind) in CONTROLS.items():
            velocity, clipped = predict(inv, picks, tau, kind)
            x = 1000 * (1 / velocity.ravel() - inv.s0)
            arms[arm] = {"errors": common.errors(truth, picks, velocity, q),
                         "clean_time_ms": float(1000 * np.sqrt(np.mean((q @ (1 / velocity.ravel() - 1 / truth.ravel()))**2))),
                         "clipped_fraction": clipped, "diagnostics": diagnostics(inv, x, y)}
        velocity, diag = solve(inv, picks)
        arms["safeguarded"] = {"errors": common.errors(truth, picks, velocity, q),
                               "clean_time_ms": float(1000 * np.sqrt(np.mean((q @ (1 / velocity.ravel() - 1 / truth.ravel()))**2))),
                               "diagnostics": diag}
        rows.append({"record": record, "arms": arms})
    return rows


def summarize(rows, intervals=False):
    names = (*CONTROLS, "safeguarded")
    values = {a: np.array([r["arms"][a]["errors"] for r in rows]) for a in names}
    means = {a: {"errors": values[a].mean(axis=0).tolist(),
                 "clean_time_ms": float(np.mean([r["arms"][a]["clean_time_ms"] for r in rows])),
                 **{k: float(np.mean([r["arms"][a]["diagnostics"][k] for r in rows]))
                    for k in ("objective", "projected_step_inf", "bound_fraction")}} for a in names}
    comparisons = {}
    for a in CONTROLS:
        x, z = values["safeguarded"], values[a]
        comparisons[a] = {"ratio": (x.mean(axis=0) / z.mean(axis=0)).tolist()}
        if intervals:
            comparisons[a]["ci95"] = [common.interval(x[:, j], z[:, j]) for j in range(2)]
    stops = {s: sum(r["arms"]["safeguarded"]["diagnostics"]["stop"] == s for r in rows)
             for s in ("stationary", "update_cap", "line_search_failed")}
    return {"means": means, "comparisons": comparisons, "stops": stops}


def run(output):
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("Use a new external output directory")
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    sources = {p.name: common.digest(p) for p in SOURCES}
    all_ops = common.physics.operators()
    dev_ops = {k: all_ops[k] for k in ("A", "B")}
    dev = evaluate("development", dev_ops)
    ds = summarize(dev)
    means, comp = ds["means"], ds["comparisons"]
    eligible = (means["safeguarded"]["objective"] < means["cauchy8"]["objective"] and
                all(all(r < 1 for r in comp[a]["ratio"]) for a in ("cauchy8", "quadratic")))
    freeze = {"schema": "geophysics.m12-cauchy-stationarity-freeze/v1", "sources": sources,
              "splits": SPLITS, "development_manifest": common.physics.canonical_hash([r["record"] for r in dev]),
              "development": ds, "pilot_eligible": eligible,
              "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}}
    common.write_once(output / "freeze.json", freeze)
    common.write_once(output / "development.json", dev)
    pilot = evaluate("pilot", {"C": all_ops["C"]}) if eligible else []
    ps = summarize(pilot, intervals=True) if pilot else None
    gate = bool(ps) and all(all(r < 1 for r in ps["comparisons"][a]["ratio"]) and
                            all(ci[1] < 1 for ci in ps["comparisons"][a]["ci95"])
                            for a in ("cauchy8", "quadratic"))
    if pilot:
        common.write_once(output / "pilot.json", pilot)
    result = {"schema": "geophysics.m12-cauchy-stationarity-result/v1", "freeze_sha256": common.digest(output / "freeze.json"),
              "development_sha256": common.digest(output / "development.json"),
              "pilot_sha256": common.digest(output / "pilot.json") if pilot else None,
              "operators": {k: operator_report(v["oracle"]) for k, v in all_ops.items()},
              "pilot": ps, "pilot_gate": gate, "confirmation_opened": False,
              "scientific_acceptance": False, "wall_seconds": time.perf_counter() - start}
    common.write_once(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    result = run(parser.parse_args().output.resolve())
    print(json.dumps({k: result[k] for k in ("pilot", "pilot_gate", "confirmation_opened", "wall_seconds")}, indent=2))
