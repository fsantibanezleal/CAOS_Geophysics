"""Evaluate a frozen operator-matched learned-prior inverse on fresh cohorts."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_operator_matched as prior  # noqa: E402
import velocity_learned_prior as solver  # noqa: E402

SEEDS = {"calibration": 817001, "id_test": 827001, "family_only": 837001,
         "acquisition_only": 847001, "joint_ood": 857001}
GAMMAS = (0., .001, .01, .1, 1., 10., 100.)


def cohort(name, ops, fixture=False):
    # Keep the original generator's family/layout law without changing global seeds.
    import numpy as np
    physics = prior.study.physics
    families = physics.TRAIN_FAMILIES if name in ("calibration", "id_test", "acquisition_only") else physics.TEST_FAMILIES
    layouts = ("C",) if name in ("acquisition_only", "joint_ood") else ("A", "B")
    records, velocities, observations, acquisitions = [], [], [], []
    for i in range(min(12, prior.study.COUNTS[name]) if fixture else prior.study.COUNTS[name]):
        seed, family = SEEDS[name] + i, families[i % len(families)]
        layout = layouts[(i // len(families)) % len(layouts)]
        rng = np.random.default_rng(seed)
        velocity = physics.velocity_family(family, rng)
        observed = ops[layout]["oracle"] @ (1. / velocity.ravel()) + rng.normal(0., physics.NOISE_S, len(ops[layout]["oracle"]))
        records.append({"id": f"m12-learned-prior-1:{name}:{seed}:{family}:{layout}", "seed": seed,
                        "family": family, "acquisition": layout,
                        "velocity_sha256": physics.sha256_bytes(velocity.astype("<f4").tobytes()),
                        "noisy_picks_sha256": physics.sha256_bytes(observed.astype("<f8").tobytes())})
        velocities.append(velocity); observations.append(observed); acquisitions.append(layout)
    return {"records": records, "velocity": np.stack(velocities), "observed": np.stack(observations),
            "acquisition": np.asarray(acquisitions), "manifest_sha256": physics.canonical_hash(records)}


def calculate(source, fixture=False):
    study = prior.study
    receipt, checkpoint = study.previous._verified_base(source)
    model = study.learned.load_checkpoint(checkpoint, receipt["checkpoint_sha256"], "cpu")
    ops = study.physics.operators()
    calibration = cohort("calibration", ops, fixture)
    lam, lambda_scores = study.physics.select_classical(calibration, prior.matched.matched_operators(ops))
    _, estimate = prior.matched.estimate(calibration, ops, lam, model)
    baseline = solver.predict(calibration, ops, lam, 0.)
    grid, eligible = {}, []
    for gamma in GAMMAS:
        candidate = solver.predict(calibration, ops, lam, gamma, estimate)
        score = study.physics.score(calibration, candidate, baseline, ops, float("inf"))
        v, t = score["learned_to_classical_velocity_ratio"], score["learned_to_classical_oracle_ratio"]
        grid[str(gamma)] = [v, t]
        if v < 1 and t < 1:
            eligible.append(((v+t)/2, gamma))
    gamma = min(eligible)[1] if eligible else 0.
    freeze = {"lambda": lam, "lambda_scores": lambda_scores, "gamma": gamma,
              "grid": grid, "calibration_sha256": calibration["manifest_sha256"]}
    return ops, model, receipt, freeze


def evaluate(ops, model, freeze, fixture=False):
    study = prior.study
    results = {}
    for name in (() if fixture else study.previous.TEST_NAMES):
        data = cohort(name, ops)
        _, estimate = prior.matched.estimate(data, ops, freeze["lambda"], model)
        base = solver.predict(data, ops, freeze["lambda"], 0.)
        candidate = solver.predict(data, ops, freeze["lambda"], freeze["gamma"], estimate)
        results[name] = {"score": study.physics.score(data, candidate, base, ops, float("inf")), "manifest": data["records"]}
    joint = results.get("joint_ood", {}).get("score")
    supported = bool(joint and joint["learned_to_classical_velocity_ratio"] < 1 and joint["learned_to_classical_oracle_ratio"] < 1)
    return {"protocol": "m12-learned-prior-1", "fixture": fixture, "supported": supported, "results": results}


def run(output, source, fixture=False):
    output.mkdir(parents=True, exist_ok=False)
    paths = [Path(__file__), Path(solver.__file__), Path(prior.__file__), Path(prior.matched.__file__),
             Path(prior.study.__file__), Path(prior.study.previous.__file__), Path(prior.study.physics.__file__),
             Path(prior.study.learned.__file__), Path(prior.study.features.__file__), Path(prior.study.bounded.__file__)]
    intent = {"protocol": "m12-learned-prior-1", "seeds": SEEDS, "gammas": GAMMAS, "fixture": fixture,
              "sources": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    prior.study.write_once(output / "intent.json", intent)
    ops, model, receipt, freeze = calculate(source, fixture)
    intent_checkpoint = receipt["checkpoint_sha256"]
    prior.study.write_once(output / "checkpoint.json", {"sha256": intent_checkpoint})
    prior.study.write_once(output / "freeze.json", freeze)
    result = evaluate(ops, model, freeze, fixture)
    prior.study.write_once(output / "result.json", result)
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
    print(json.dumps({"supported": run(out, args.source_run.resolve(), args.fixture)["supported"]}))
