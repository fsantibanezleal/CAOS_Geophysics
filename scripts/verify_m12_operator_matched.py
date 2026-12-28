"""Independently replay the frozen operator-matched M12 comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_operator_matched as study  # noqa: E402
from verify_m12_bounded_projection import compare  # noqa: E402


def verify(directory, source):
    intent, freeze, result = [json.loads((directory / f"{name}.json").read_bytes())
                            for name in ("intent", "freeze", "result")]
    paths = [Path(study.__file__), Path(study.matched.__file__), Path(study.study.__file__),
             Path(study.study.bounded.__file__), Path(study.study.previous.__file__),
             Path(study.study.physics.__file__), Path(study.study.learned.__file__), Path(study.study.features.__file__)]
    compare({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}, intent["sources"])
    compare(study.SEEDS, intent["seeds"])
    if intent["fixture"] or result["fixture"]:
        raise ValueError("fixture cannot qualify as full evidence")
    receipt, checkpoint = study.study.previous._verified_base(source)
    compare(receipt["checkpoint_sha256"], intent["checkpoint_sha256"])
    model = study.study.learned.load_checkpoint(checkpoint, receipt["checkpoint_sha256"], "cpu")
    ops = study.study.physics.operators()
    bases = {k: study.study.previous.nullspace_basis(v["oracle"]) for k, v in ops.items()}
    calibration = study.cohort("calibration", ops)
    lam, scores = study.study.physics.select_classical(calibration, study.matched.matched_operators(ops))
    compare(lam, freeze["lambda"]); compare(scores, freeze["lambda_scores"])
    compare(calibration["manifest_sha256"], freeze["calibration_sha256"])
    base, prediction = study.matched.estimate(calibration, ops, lam, model)
    grid, eligible = {}, []
    for alpha in study.study.previous.ALPHAS:
        candidate, _ = study.matched.refine(calibration, base, prediction, ops, alpha, bases)
        score = study.study.physics.score(calibration, candidate, base, ops, float("inf"))
        v, t = score["learned_to_classical_velocity_ratio"], score["learned_to_classical_oracle_ratio"]
        grid[str(alpha)] = [v, t]
        if v < 1 and t < 1:
            eligible.append(((v+t)/2, alpha))
    alpha = min(eligible)[1] if eligible else 0.
    compare(grid, freeze["grid"]); compare(alpha, freeze["alpha"])
    for name in study.study.previous.TEST_NAMES:
        data = study.cohort(name, ops)
        base, prediction = study.matched.estimate(data, ops, lam, model)
        candidate, diagnostics = study.matched.refine(data, base, prediction, ops, alpha, bases)
        saved = result["results"][name]
        compare(data["records"], saved["manifest"])
        compare(diagnostics, saved["projection"])
        compare(study.study.physics.score(data, candidate, base, ops, float("inf")), saved["score"])
    joint = result["results"]["joint_ood"]["score"]
    supported = joint["learned_to_classical_velocity_ratio"] < 1 and joint["learned_to_classical_oracle_ratio"] < 1
    compare(supported, result["supported"])
    return {"verified": True, "supported": supported, "velocity_ratio": joint["learned_to_classical_velocity_ratio"],
            "oracle_ratio": joint["learned_to_classical_oracle_ratio"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path); parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.source), sort_keys=True))
