"""Run the predeclared M12 box-feasible projection study once on fresh cohorts."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import velocity_bounded_nullspace as bounded  # noqa: E402
import velocity_nullspace_refinement_v11 as previous  # noqa: E402
import velocity_residual_learning as learned  # noqa: E402
import velocity_physics_refinement as features  # noqa: E402
import velocity_validation as physics  # noqa: E402

SEEDS = {"calibration": 617001, "id_test": 627001, "family_only": 637001,
         "acquisition_only": 647001, "joint_ood": 657001}
COUNTS = previous.COUNTS.copy()


def cohort(name, ops, fixture=False):
    if name not in SEEDS:
        raise ValueError("unknown cohort")
    families = physics.TRAIN_FAMILIES if name in ("calibration", "id_test", "acquisition_only") else physics.TEST_FAMILIES
    layouts = ("C",) if name in ("acquisition_only", "joint_ood") else ("A", "B")
    records, velocities, observations, acquisitions = [], [], [], []
    for i in range(min(12, COUNTS[name]) if fixture else COUNTS[name]):
        seed, family = SEEDS[name] + i, families[i % len(families)]
        layout = layouts[(i // len(families)) % len(layouts)]
        rng = np.random.default_rng(seed)
        velocity = physics.velocity_family(family, rng)
        observed = ops[layout]["oracle"] @ (1. / velocity.ravel()) + rng.normal(0., physics.NOISE_S, len(ops[layout]["oracle"]))
        records.append({"id": f"m12-box-projection-1:{name}:{seed}:{family}:{layout}", "seed": seed,
                        "family": family, "acquisition": layout,
                        "velocity_sha256": physics.sha256_bytes(velocity.astype("<f4").tobytes()),
                        "noisy_picks_sha256": physics.sha256_bytes(observed.astype("<f8").tobytes())})
        velocities.append(velocity); observations.append(observed); acquisitions.append(layout)
    return {"records": records, "velocity": np.stack(velocities), "observed": np.stack(observations),
            "acquisition": np.asarray(acquisitions), "manifest_sha256": physics.canonical_hash(records)}


def prediction(data, ops, lam, model, bases):
    base = physics.classical_predict(data, ops, lam)
    # The checkpoint expects the original geometry features plus the baseline.
    data["features"] = np.stack([features.input_features(t, ops[l]["cell"])
                                  for t, l in zip(data["observed"], data["acquisition"], strict=True)])
    previous._attach_model_features(data, base)
    estimate, _ = learned.predict(model, data, "cpu")
    return base, estimate


def write_once(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))
        stream.write("\n")


def execute(output, source, fixture=False):
    started = time.perf_counter()
    receipt, checkpoint = previous._verified_base(source)
    model = learned.load_checkpoint(checkpoint, receipt["checkpoint_sha256"], "cpu")
    ops = physics.operators()
    bases = {k: previous.nullspace_basis(v["cell"]) for k, v in ops.items()}
    output.mkdir(parents=True, exist_ok=False)
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
               (Path(__file__), Path(bounded.__file__), Path(previous.__file__), Path(physics.__file__), Path(learned.__file__))}
    write_once(output / "intent.json", {"protocol": "m12-box-projection-1", "sources": sources,
               "seeds": SEEDS, "counts": COUNTS, "alphas": previous.ALPHAS,
               "checkpoint_sha256": receipt["checkpoint_sha256"], "fixture": fixture})
    calibration = cohort("calibration", ops, fixture)
    lam, lambda_scores = physics.select_classical(calibration, ops)
    base, estimate = prediction(calibration, ops, lam, model, bases)
    grid, eligible = {}, []
    for alpha in previous.ALPHAS:
        candidate, _ = bounded.refine(calibration, base, estimate, ops, alpha, bases)
        score = physics.score(calibration, candidate, base, ops, float("inf"))
        v, t = score["learned_to_classical_velocity_ratio"], score["learned_to_classical_oracle_ratio"]
        grid[str(alpha)] = [v, t]
        if v < 1 and t < 1:
            eligible.append(((v+t)/2, alpha))
    alpha = min(eligible)[1] if eligible else 0.
    write_once(output / "freeze.json", {"lambda": lam, "lambda_scores": lambda_scores,
               "alpha": alpha, "grid": grid, "calibration_sha256": calibration["manifest_sha256"]})
    results = {}
    for name in (() if fixture else previous.TEST_NAMES):
        data = cohort(name, ops)
        base, estimate = prediction(data, ops, lam, model, bases)
        candidate, diagnostic = bounded.refine(data, base, estimate, ops, alpha, bases)
        old, _ = previous.project_correction(data, base, estimate, ops, alpha, bases)
        results[name] = {"bounded": physics.score(data, candidate, base, ops, float("inf")),
                         "clip_after_projection": physics.score(data, old, base, ops, float("inf")),
                         "projection": diagnostic, "manifest": data["records"]}
    joint = results.get("joint_ood", {}).get("bounded")
    supported = bool(joint and joint["learned_to_classical_velocity_ratio"] < 1
                     and joint["learned_to_classical_oracle_ratio"] < 1)
    report = {"protocol": "m12-box-projection-1", "fixture": fixture, "supported": supported,
              "results": results, "wall_seconds": time.perf_counter()-started,
              "python": platform.python_version(), "numpy": np.__version__}
    write_once(output / "result.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()
    out = args.output.resolve()
    if any((p / ".git").exists() for p in (out, *out.parents)):
        parser.error("output must be outside Git checkouts")
    result = execute(out, args.source_run.resolve(), args.fixture)
    print(json.dumps({"supported": result["supported"], "wall_seconds": result["wall_seconds"]}))
