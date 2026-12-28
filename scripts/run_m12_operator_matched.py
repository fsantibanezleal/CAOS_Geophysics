"""Fresh operator-matched M12 test of the frozen box projection mechanism."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_bounded_projection as study  # noqa: E402
import velocity_operator_matched as matched  # noqa: E402

SEEDS = {"calibration": 717001, "id_test": 727001, "family_only": 737001,
         "acquisition_only": 747001, "joint_ood": 757001}


def cohort(name, ops, fixture=False):
    # Reuse the fixed generator without mutating its global seed table.
    families = study.physics.TRAIN_FAMILIES if name in ("calibration", "id_test", "acquisition_only") else study.physics.TEST_FAMILIES
    layouts = ("C",) if name in ("acquisition_only", "joint_ood") else ("A", "B")
    records, velocities, observations, acquisitions = [], [], [], []
    for i in range(min(12, study.COUNTS[name]) if fixture else study.COUNTS[name]):
        seed, family = SEEDS[name] + i, families[i % len(families)]
        layout = layouts[(i // len(families)) % len(layouts)]
        rng = np.random.default_rng(seed)
        velocity = study.physics.velocity_family(family, rng)
        observed = ops[layout]["oracle"] @ (1. / velocity.ravel()) + rng.normal(0., study.physics.NOISE_S, len(ops[layout]["oracle"]))
        records.append({"id": f"m12-matched-1:{name}:{seed}:{family}:{layout}", "seed": seed,
                        "family": family, "acquisition": layout,
                        "velocity_sha256": study.physics.sha256_bytes(velocity.astype("<f4").tobytes()),
                        "noisy_picks_sha256": study.physics.sha256_bytes(observed.astype("<f8").tobytes())})
        velocities.append(velocity); observations.append(observed); acquisitions.append(layout)
    return {"records": records, "velocity": np.stack(velocities), "observed": np.stack(observations),
            "acquisition": np.asarray(acquisitions), "manifest_sha256": study.physics.canonical_hash(records)}


def run(output, source, fixture=False):
    receipt, checkpoint = study.previous._verified_base(source)
    model = study.learned.load_checkpoint(checkpoint, receipt["checkpoint_sha256"], "cpu")
    ops = study.physics.operators()
    bases = {k: study.previous.nullspace_basis(v["oracle"]) for k, v in ops.items()}
    output.mkdir(parents=True, exist_ok=False)
    sources = [Path(__file__), Path(matched.__file__), Path(study.__file__), Path(study.bounded.__file__),
               Path(study.previous.__file__), Path(study.physics.__file__), Path(study.learned.__file__), Path(study.features.__file__)]
    study.write_once(output / "intent.json", {"protocol": "m12-matched-1", "seeds": SEEDS,
        "sources": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        "checkpoint_sha256": receipt["checkpoint_sha256"], "fixture": fixture,
        "criterion": "both joint ratios below one versus matched Q-operator classical"})
    calibration = cohort("calibration", ops, fixture)
    lam, scores = study.physics.select_classical(calibration, matched.matched_operators(ops))
    base, prediction = matched.estimate(calibration, ops, lam, model)
    grid, eligible = {}, []
    for alpha in study.previous.ALPHAS:
        candidate, _ = matched.refine(calibration, base, prediction, ops, alpha, bases)
        score = study.physics.score(calibration, candidate, base, ops, float("inf"))
        v, t = score["learned_to_classical_velocity_ratio"], score["learned_to_classical_oracle_ratio"]
        grid[str(alpha)] = [v, t]
        if v < 1 and t < 1:
            eligible.append(((v+t)/2, alpha))
    alpha = min(eligible)[1] if eligible else 0.
    study.write_once(output / "freeze.json", {"lambda": lam, "lambda_scores": scores, "alpha": alpha,
                     "grid": grid, "calibration_sha256": calibration["manifest_sha256"]})
    results = {}
    for name in (() if fixture else study.previous.TEST_NAMES):
        data = cohort(name, ops)
        base, prediction = matched.estimate(data, ops, lam, model)
        candidate, diagnostics = matched.refine(data, base, prediction, ops, alpha, bases)
        results[name] = {"score": study.physics.score(data, candidate, base, ops, float("inf")),
                         "projection": diagnostics, "manifest": data["records"]}
    joint = results.get("joint_ood", {}).get("score")
    supported = bool(joint and joint["learned_to_classical_velocity_ratio"] < 1 and joint["learned_to_classical_oracle_ratio"] < 1)
    result = {"protocol": "m12-matched-1", "fixture": fixture, "supported": supported, "results": results}
    study.write_once(output / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()
    out = args.output.resolve()
    if any((p / ".git").exists() for p in (out, *out.parents)):
        parser.error("output must be outside Git checkouts")
    print(json.dumps({"supported": run(out, args.source_run, args.fixture)["supported"]}))
