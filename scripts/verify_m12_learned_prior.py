"""Replay the operator-matched learned-prior experiment from its frozen inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_learned_prior as study  # noqa: E402
from verify_m12_bounded_projection import compare  # noqa: E402


def verify(directory, source):
    intent, checkpoint, freeze, result = [json.loads((directory / f"{name}.json").read_bytes())
        for name in ("intent", "checkpoint", "freeze", "result")]
    paths = [Path(study.__file__), Path(study.solver.__file__), Path(study.prior.__file__),
             Path(study.prior.matched.__file__), Path(study.prior.study.__file__),
             Path(study.prior.study.previous.__file__), Path(study.prior.study.physics.__file__),
             Path(study.prior.study.learned.__file__), Path(study.prior.study.features.__file__),
             Path(study.prior.study.bounded.__file__)]
    compare({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}, intent["sources"])
    compare(study.SEEDS, intent["seeds"]); compare(list(study.GAMMAS), intent["gammas"])
    if intent["fixture"] or result["fixture"]:
        raise ValueError("fixture cannot qualify as full evidence")
    ops, _, receipt, recalculated = study.calculate(source)
    compare(receipt["checkpoint_sha256"], checkpoint["sha256"])
    compare(recalculated, freeze)
    model = study.prior.study.learned.load_checkpoint(
        source / receipt["checkpoint"], receipt["checkpoint_sha256"], "cpu")
    compare(study.evaluate(ops, model, freeze), result)
    joint = result["results"]["joint_ood"]["score"]
    return {"verified": True, "supported": result["supported"],
            "velocity_ratio": joint["learned_to_classical_velocity_ratio"],
            "oracle_ratio": joint["learned_to_classical_oracle_ratio"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path); parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.source), sort_keys=True))
