"""Calibrate then independently validate a frozen-model slowness blend. No training."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_matched_training as study  # noqa: E402
from analyze_m12_calibration_forward import HASHES, forward_errors  # noqa: E402

COHORTS = {"calibration": (64, 2026122700, "train"), "id": (64, 2026122800, "train"),
           "family": (64, 2026122900, "family"), "acquisition": (64, 2026123000, "acquisition"),
           "joint": (128, 2026123100, "joint")}
BOOTSTRAP_SEED = 20261227
PROTOCOL = ROOT / "docs/design/features/velocity-physics-refinement/independent-slowness-blend-v1.md"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(directory):
    for name, sha in HASHES.items():
        if digest((directory / name).read_bytes()) != sha:
            raise ValueError(f"frozen artifact differs: {name}")
    intent = json.loads((directory / "intent.json").read_bytes())
    freeze = json.loads((directory / "freeze.json").read_bytes())
    if (intent["fixture"] or intent["sources"] != study.sources() or freeze["epoch"] != 15
            or freeze["lambda"] != 100 or freeze["checkpoint_sha256"] != HASHES["model.npz"]):
        raise ValueError("frozen study identity differs")
    return {"artifacts": HASHES, "script": digest(Path(__file__).read_bytes()),
            "protocol": digest(PROTOCOL.read_bytes()), "sources": study.sources(),
            "diagnostic": digest((ROOT / "scripts/analyze_m12_calibration_forward.py").read_bytes())}


def cohort(name, ops):
    count, seed, kind = COHORTS[name]
    families = study.physics.TEST_FAMILIES if kind in ("family", "joint") else study.physics.TRAIN_FAMILIES
    layouts = ("C",) if kind in ("acquisition", "joint") else ("A", "B")
    records, velocities, observations, labels = [], [], [], []
    for i in range(count):
        family, layout = families[i % len(families)], layouts[(i // len(families)) % len(layouts)]
        rng = np.random.default_rng(seed + i)
        velocity = study.physics.velocity_family(family, rng)
        observed = ops[layout]["oracle"] @ (1 / velocity.ravel()) + rng.normal(
            0., study.physics.NOISE_S, len(ops[layout]["oracle"]))
        records.append({"id": f"m12-slowness-blend-v1:{name}:{seed+i}:{family}:{layout}",
                        "seed": seed+i, "family": family, "acquisition": layout,
                        "velocity_sha256": digest(velocity.astype("<f4").tobytes()),
                        "noisy_picks_sha256": digest(observed.astype("<f8").tobytes())})
        velocities.append(velocity); observations.append(observed); labels.append(layout)
    return {"records": records, "velocity": np.stack(velocities), "observed": np.stack(observations),
            "acquisition": np.asarray(labels), "manifest_sha256": study.physics.canonical_hash(records)}


def blend(base, learned, alpha):
    base, learned = np.asarray(base, dtype=float), np.asarray(learned, dtype=float)
    if (base.shape != learned.shape or not np.isfinite(alpha) or not 0 <= alpha <= 1
            or not np.isfinite(base).all() or not np.isfinite(learned).all()
            or np.any(base < 1400-1e-8) or np.any(base > 4000+1e-8)
            or np.any(learned < 1400-1e-8) or np.any(learned > 4000+1e-8)):
        raise ValueError("invalid bounded blend")
    return 1 / ((1-alpha)/base + alpha/learned)


def select_alpha(data, base, learned, ops):
    """Exact scalar least squares for mean clean-time MSE, then velocity guard."""
    numerator = denominator = 0.
    for i, layout in enumerate(data["acquisition"]):
        q = ops[layout]["oracle"]
        truth = q @ (1 / data["velocity"][i].ravel().astype(float))
        error = q @ (1 / base[i].ravel()) - truth
        change = q @ (1 / learned[i].ravel() - 1 / base[i].ravel())
        numerator -= float(np.mean(error * change))
        denominator += float(np.mean(change**2))
    optimum = numerator / denominator if denominator > 0 else 0.
    alpha = float(np.clip(optimum, 0, 1))
    candidate = blend(base, learned, alpha)
    def velocity_rmse(v):
        return float(np.sqrt(np.mean((v-data["velocity"])**2, axis=(1, 2))).mean())
    baseline_error, candidate_error = velocity_rmse(base), velocity_rmse(candidate)
    return {"unconstrained_alpha": optimum, "clipped_alpha": alpha,
            "alpha": alpha if candidate_error < baseline_error else 0.,
            "classical_velocity_rmse_m_s": baseline_error, "candidate_velocity_rmse_m_s": candidate_error}


def predict(data, ops, directory):
    base = study.prepare(data, ops, 100.)
    model = study.learned.load_checkpoint(directory / "model.npz", HASHES["model.npz"], "cpu")
    estimate, _ = study.learned.predict(model, data, "cpu")
    return base, estimate


def paired_ratio(candidate, base):
    if np.any(base <= 0) or not np.isfinite(candidate).all() or not np.isfinite(base).all():
        raise ValueError("invalid paired metric")
    indices = np.random.default_rng(BOOTSTRAP_SEED).integers(0, len(base), size=(5000, len(base)))
    ratios = candidate[indices].mean(axis=1) / base[indices].mean(axis=1)
    return {"ratio": float(candidate.mean()/base.mean()), "ci95": np.quantile(ratios, [.025, .975]).tolist()}


def evaluate(data, base, learned, alpha, ops):
    methods = {"classical": base, "learned": learned, "blend": blend(base, learned, alpha)}
    errors = {k: forward_errors(data, v, ops) for k, v in methods.items()}
    metrics = ("velocity_rmse_m_s", "clean_rmse_ms", "observed_rmse_ms")
    ratios = {key: paired_ratio(errors["blend"][key], errors["classical"][key]) for key in metrics}
    return {"count": len(data["records"]), "manifest_sha256": data["manifest_sha256"],
            "mean_rmse": {method: {k: float(v[k].mean()) for k in metrics} for method, v in errors.items()},
            "blend_to_classical": ratios}


def calibrate(directory):
    ident = identity(directory)
    ops = study.physics.operators()
    data = cohort("calibration", ops)
    base, learned = predict(data, ops, directory)
    return {"schema": "geophysics.m12-slowness-blend-freeze/v1", "identity": ident,
            "calibration_manifest_sha256": data["manifest_sha256"], "selection": select_alpha(data, base, learned, ops)}


def validate(directory, freeze_path, expected_sha):
    raw = freeze_path.read_bytes()
    if digest(raw) != expected_sha:
        raise ValueError("freeze hash differs")
    frozen = json.loads(raw)
    if frozen["schema"] != "geophysics.m12-slowness-blend-freeze/v1" or frozen["identity"] != identity(directory):
        raise ValueError("freeze identity differs")
    alpha = frozen["selection"]["alpha"]
    ops = study.physics.operators()
    results = {}
    for name in ("id", "family", "acquisition", "joint"):
        data = cohort(name, ops)
        base, learned = predict(data, ops, directory)
        result = evaluate(data, base, learned, alpha, ops)
        families = np.asarray([r["family"] for r in data["records"]])
        result["families"] = {}
        for family in np.unique(families):
            ids = np.flatnonzero(families == family)
            subset = {k: ([v[i] for i in ids] if k == "records" else v[ids])
                      for k, v in data.items() if k != "manifest_sha256"}
            subset["manifest_sha256"] = study.physics.canonical_hash(subset["records"])
            result["families"][str(family)] = evaluate(subset, base[ids], learned[ids], alpha, ops)
        results[name] = result
    joint = results["joint"]["blend_to_classical"]
    passed = (all(joint[k]["ratio"] < 1 and joint[k]["ci95"][1] < 1
                  for k in ("velocity_rmse_m_s", "clean_rmse_ms"))
              and joint["observed_rmse_ms"]["ratio"] < 1)
    return {"schema": "geophysics.m12-slowness-blend-validation/v1", "freeze_sha256": expected_sha,
            "alpha": alpha, "results": results, "joint_criterion_passed": passed,
            "scope": "fresh synthetic realizations in known families; no field or novelty claim"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("calibrate", "validate"))
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256")
    args = parser.parse_args()
    import torch
    torch.set_num_threads(1)
    if args.phase == "calibrate":
        result = calibrate(args.study)
        raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        with args.freeze.open("xb") as stream:
            stream.write(raw)
        print(json.dumps({"freeze_sha256": digest(raw), "selection": result["selection"]}, indent=2))
    else:
        if not args.freeze_sha256:
            parser.error("validation requires the precommitted --freeze-sha256")
        print(json.dumps(validate(args.study, args.freeze, args.freeze_sha256), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
