"""Replay the frozen M12 evaluation on CPU without retraining."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_matched_training as study  # noqa: E402
from verify_m12_bounded_projection import compare  # noqa: E402


def verify(directory):
    intent, freeze, result = [json.loads((directory / f"{name}.json").read_bytes())
                            for name in ("intent", "freeze", "result")]
    if intent["fixture"] or result["fixture"]:
        raise ValueError("fixture cannot qualify as full evidence")
    compare(study.sources(), intent["sources"])
    compare(study.SEEDS, intent["seeds"])
    compare(study.COUNTS, intent["counts"])
    compare(intent["epochs"], 40)
    eligible = [(1., 0)]
    compare([h["epoch"] for h in freeze["history"]], list(range(1, 41)))
    for h in freeze["history"]:
        v, t = h["velocity_ratio"], h["oracle_ratio"]
        if v < 1 and t < 1:
            eligible.append(((v+t)/2, h["epoch"]))
    compare(min(eligible)[1], freeze["epoch"])
    model = study.learned.load_checkpoint(directory / "model.npz", freeze["checkpoint_sha256"], "cpu")
    ops = study.physics.operators()
    validation = study.cohort("calibration", ops)
    training = study.cohort("train", ops)
    compare(training["manifest_sha256"], freeze["train_sha256"])
    compare(validation["manifest_sha256"], freeze["validation_sha256"])
    lam, scores = study.physics.select_classical(validation, study.matched_operators(ops))
    compare(lam, freeze["lambda"])
    compare(scores, freeze["lambda_scores"])
    for name in study.generator.study.previous.TEST_NAMES:
        data = study.cohort(name, ops)
        base = study.prepare(data, ops, lam)
        estimate, _ = study.learned.predict(model, data, "cpu")
        compare(data["records"], result["results"][name]["manifest"])
        compare(study.physics.score(data, estimate, base, ops, float("inf")), result["results"][name]["score"])
    joint = result["results"]["joint_ood"]["score"]
    supported = joint["learned_to_classical_velocity_ratio"] < 1 and joint["learned_to_classical_oracle_ratio"] < 1
    compare(supported, result["supported"])
    return {"verified": True, "supported": supported, "epoch": freeze["epoch"], "joint": joint}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory), sort_keys=True))
