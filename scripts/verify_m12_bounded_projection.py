"""Replay the frozen box-projection study without changing its results."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_bounded_projection as study  # noqa: E402


def compare(a, b, path="root"):
    if isinstance(a, dict):
        if not isinstance(b, dict) or set(a) != set(b):
            raise ValueError(f"keys differ: {path}")
        for key in a:
            compare(a[key], b[key], f"{path}/{key}")
    elif isinstance(a, list):
        if not isinstance(b, list) or len(a) != len(b):
            raise ValueError(f"length differs: {path}")
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            compare(x, y, f"{path}/{i}")
    elif isinstance(a, float):
        if not np.isclose(a, b, rtol=1e-9, atol=1e-10):
            raise ValueError(f"numeric mismatch: {path}")
    elif a != b:
        raise ValueError(f"value differs: {path}")


def verify(directory, source):
    intent, frozen, result = [json.loads((directory / f"{name}.json").read_bytes())
                              for name in ("intent", "freeze", "result")]
    paths = [Path(study.__file__), Path(study.bounded.__file__), Path(study.previous.__file__),
             Path(study.physics.__file__), Path(study.learned.__file__)]
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    compare(sources, intent["sources"])
    compare(study.SEEDS, intent["seeds"])
    compare(study.COUNTS, intent["counts"])
    compare(list(study.previous.ALPHAS), intent["alphas"])
    if intent["fixture"] or result["fixture"]:
        raise ValueError("fixture cannot qualify as full evidence")
    receipt, checkpoint = study.previous._verified_base(source)
    compare(receipt["checkpoint_sha256"], intent["checkpoint_sha256"])
    model = study.learned.load_checkpoint(checkpoint, receipt["checkpoint_sha256"], "cpu")
    ops = study.physics.operators()
    bases = {k: study.previous.nullspace_basis(v["cell"]) for k, v in ops.items()}
    calibration = study.cohort("calibration", ops)
    lam, scores = study.physics.select_classical(calibration, ops)
    compare(lam, frozen["lambda"])
    compare(scores, frozen["lambda_scores"])
    compare(calibration["manifest_sha256"], frozen["calibration_sha256"])
    base, estimate = study.prediction(calibration, ops, lam, model, bases)
    grid, eligible = {}, []
    for alpha in study.previous.ALPHAS:
        candidate, _ = study.bounded.refine(calibration, base, estimate, ops, alpha, bases)
        score = study.physics.score(calibration, candidate, base, ops, float("inf"))
        v, t = score["learned_to_classical_velocity_ratio"], score["learned_to_classical_oracle_ratio"]
        grid[str(alpha)] = [v, t]
        if v < 1 and t < 1:
            eligible.append(((v+t)/2, alpha))
    alpha = min(eligible)[1] if eligible else 0.
    compare(grid, frozen["grid"])
    compare(alpha, frozen["alpha"])
    for name in study.previous.TEST_NAMES:
        data = study.cohort(name, ops)
        base, estimate = study.prediction(data, ops, lam, model, bases)
        candidate, diagnostics = study.bounded.refine(data, base, estimate, ops, alpha, bases)
        old, _ = study.previous.project_correction(data, base, estimate, ops, alpha, bases)
        saved = result["results"][name]
        compare(data["records"], saved["manifest"])
        compare(diagnostics, saved["projection"])
        compare(study.physics.score(data, candidate, base, ops, float("inf")), saved["bounded"])
        compare(study.physics.score(data, old, base, ops, float("inf")), saved["clip_after_projection"])
    joint = result["results"]["joint_ood"]["bounded"]
    supported = joint["learned_to_classical_velocity_ratio"] < 1 and joint["learned_to_classical_oracle_ratio"] < 1
    compare(supported, result["supported"])
    return {"verified": True, "supported": supported, "joint_velocity_ratio": joint["learned_to_classical_velocity_ratio"],
            "joint_oracle_ratio": joint["learned_to_classical_oracle_ratio"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.source), sort_keys=True))
