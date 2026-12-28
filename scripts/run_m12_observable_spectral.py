"""Evaluate the fixed M12 observable spectral estimator on fresh synthetic cases."""
import argparse
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy

import run_m12_split_concordant_edges as common
from velocity_observable_spectral import ObservableSpectral
from velocity_single_pilot_edges import predict
from velocity_split_concordant_edges import Inverse

ROOT = common.ROOT
SOURCES = [Path(__file__), Path(common.__file__), Path(common.physics.__file__),
           ROOT / "data-pipeline/velocity_observable_spectral.py",
           ROOT / "data-pipeline/velocity_single_pilot_edges.py",
           ROOT / "data-pipeline/velocity_split_concordant_edges.py",
           ROOT / "docs/design/features/m12-velocity-validation/observable-spectral-protocol.md"]
SPLITS = {"development": (48, 1707001, common.physics.TRAIN_FAMILIES, ("A", "B")),
          "pilot": (48, 1717001, common.physics.TEST_FAMILIES, ("C",)),
          "reserved": (128, 1727001, common.physics.TEST_FAMILIES, ("C",))}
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


def evaluate(name, ops, inverses, models):
    rows = []
    for record, truth, picks, q in cases(name, ops):
        layout = record["layout"]
        inv, model = inverses[layout], models[layout]
        arms = {}
        for arm, (tau, kind) in CONTROLS.items():
            velocity, clipped = predict(inv, picks, tau, kind)
            arms[arm] = {"errors": common.errors(truth, picks, velocity, q), "clipped_fraction": clipped,
                         "clean_time_ms": float(1000 * np.sqrt(np.mean((q @ (1 / velocity.ravel() - 1 / truth.ravel()))**2)))}
        velocity, clipped, count = model.predict(picks)
        arms["spectral"] = {"errors": common.errors(truth, picks, velocity, q), "clipped_fraction": clipped,
                            "clean_time_ms": float(1000 * np.sqrt(np.mean((q @ (1 / velocity.ravel() - 1 / truth.ravel()))**2))),
                            "retained": count, "components": model.error_components(truth, picks)}
        arms["quadratic"]["components"] = model.error_components(truth, picks, threshold=0)
        rows.append({"record": record, "arms": arms})
    return rows


def summarize(rows, intervals=False):
    names = (*CONTROLS, "spectral")
    values = {a: np.array([r["arms"][a]["errors"] for r in rows]) for a in names}
    means = {a: {"errors": values[a].mean(axis=0).tolist(),
                 **{k: float(np.mean([r["arms"][a][k] for r in rows])) for k in ("clean_time_ms", "clipped_fraction")}}
             for a in names}
    for a in ("quadratic", "spectral"):
        means[a]["components"] = {k: float(np.mean([r["arms"][a]["components"][k] for r in rows]))
                                    for k in ("row_squared", "null_squared")}
    means["spectral"]["retained"] = float(np.mean([r["arms"]["spectral"]["retained"] for r in rows]))
    comparisons = {}
    for a in CONTROLS:
        x, z = values["spectral"], values[a]
        comparisons[a] = {"ratio": (x.mean(axis=0) / z.mean(axis=0)).tolist()}
        if intervals:
            comparisons[a]["ci95"] = [common.interval(x[:, j], z[:, j]) for j in range(2)]
    return {"means": means, "comparisons": comparisons}


def run(output):
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("Use a new external output directory")
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    ops = common.physics.operators()
    inverses = {k: Inverse(v["oracle"], 100) for k, v in ops.items()}
    h = 0.01 * np.eye(256) + 100 * common.physics._difference_gram()
    models = {k: ObservableSpectral(inv, h) for k, inv in inverses.items()}
    freeze = {"schema": "geophysics.m12-observable-spectral-freeze/v1",
              "sources": {p.name: common.digest(p) for p in SOURCES}, "splits": SPLITS,
              "operators": {k: {"rank": len(m.d), "nullity": 256 - len(m.d),
                                "rank_tolerance": m.tolerance, "threshold": float(m.threshold),
                                "largest_singular": float(m.d[0]), "smallest_singular": float(m.d[-1])}
                            for k, m in models.items()},
              "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}}
    common.write_once(output / "freeze.json", freeze)
    summaries = {}
    for split in ("development", "pilot"):
        rows = evaluate(split, ops, inverses, models)
        common.write_once(output / (split + ".json"), rows)
        summaries[split] = summarize(rows, intervals=split == "pilot")
    pilot = summaries["pilot"]["comparisons"]
    gate = all(all(r < 1 for r in pilot[a]["ratio"]) and all(ci[1] < 1 for ci in pilot[a]["ci95"])
               for a in ("quadratic", "cauchy8"))
    result = {"schema": "geophysics.m12-observable-spectral-result/v1",
              "receipts": {n: common.digest(output / n) for n in ("freeze.json", "development.json", "pilot.json")},
              "summaries": summaries, "pilot_gate": gate, "confirmation_opened": False,
              "scientific_acceptance": False, "wall_seconds": time.perf_counter() - start}
    common.write_once(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    result = run(parser.parse_args().output.resolve())
    print(json.dumps({k: result[k] for k in ("pilot_gate", "confirmation_opened", "wall_seconds")}, indent=2))
