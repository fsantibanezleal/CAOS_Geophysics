"""Separate clean synthetic forward error from noisy-pick fit on calibration only.

Does not load result.json or generate any test cohort. No training or selection.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_matched_training as study  # noqa: E402

HASHES = {
    "intent.json": "09d5963a97f6c49ca356dd56a3d4fb64f82f11a3283efdf58952208c0efa0270",
    "freeze.json": "70851cdb4c66c7ae6133e4a16d1274e92e767e353f94a5ecb28c01633728328e",
    "model.npz": "59a984b0556e40265f50e92b529332acce669b8736d1fc9742a3eda9b9063c16",
}


def forward_errors(data, estimate, operators):
    """Return per-realization clean/noisy RMSE and the MSE decomposition in ms."""
    truth = np.asarray(data["velocity"], dtype=np.float64)
    estimate = np.asarray(estimate, dtype=np.float64)
    observed = np.asarray(data["observed"], dtype=np.float64)
    layouts = np.asarray(data["acquisition"])
    if (estimate.shape != truth.shape or truth.shape != (len(layouts), 16, 16)
            or observed.ndim != 2 or len(observed) != len(layouts)
            or not np.isfinite(estimate).all() or not np.isfinite(truth).all()
            or not np.isfinite(observed).all() or np.any(estimate <= 0) or np.any(truth <= 0)):
        raise ValueError("invalid forward comparison inputs")
    result = {}
    for layout in np.unique(layouts):
        ids = np.flatnonzero(layouts == layout)
        q = operators[layout]["oracle"]
        clean = (1 / truth[ids].reshape(len(ids), -1)) @ q.T
        predicted = (1 / estimate[ids].reshape(len(ids), -1)) @ q.T
        noise = (observed[ids] - clean) * 1000
        fit = (predicted - observed[ids]) * 1000
        error = (predicted - clean) * 1000
        values = {"clean_rmse_ms": np.sqrt(np.mean(error**2, axis=1)),
                  "observed_rmse_ms": np.sqrt(np.mean(fit**2, axis=1)),
                  "noise_mse_ms2": np.mean(noise**2, axis=1),
                  "cross_term_ms2": 2 * np.mean(fit * noise, axis=1)}
        if not np.allclose(values["clean_rmse_ms"]**2,
                           values["observed_rmse_ms"]**2 + values["noise_mse_ms2"] + values["cross_term_ms2"],
                           rtol=1e-10, atol=1e-12):
            raise ValueError("forward-error decomposition failed")
        for key, value in values.items():
            result.setdefault(key, np.empty(len(layouts)))[ids] = value
    result["velocity_rmse_m_s"] = np.sqrt(np.mean((estimate - truth)**2, axis=(1, 2)))
    return result


def analyze(directory):
    for name, expected in HASHES.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"frozen artifact differs: {name}")
    intent = json.loads((directory / "intent.json").read_bytes())
    freeze = json.loads((directory / "freeze.json").read_bytes())
    if (intent["fixture"] or intent["sources"] != study.sources()
            or freeze["checkpoint_sha256"] != HASHES["model.npz"] or freeze["epoch"] != 15
            or freeze["lambda"] != 100):
        raise ValueError("frozen study source or selection differs")
    import torch
    torch.set_num_threads(1)
    ops = study.physics.operators()
    data = study.cohort("calibration", ops)
    if data["manifest_sha256"] != freeze["validation_sha256"]:
        raise ValueError("calibration manifest differs")
    base = study.prepare(data, ops, freeze["lambda"])
    model = study.learned.load_checkpoint(directory / "model.npz", HASHES["model.npz"], "cpu")
    estimate, _ = study.learned.predict(model, data, "cpu")
    baseline = forward_errors(data, base, ops)
    learned = forward_errors(data, estimate, ops)
    families = np.asarray([r["family"] for r in data["records"]])

    def summary(mask):
        b = {k: float(v[mask].mean()) for k, v in baseline.items()}
        m = {k: float(v[mask].mean()) for k, v in learned.items()}
        return {"count": int(mask.sum()), "classical": b, "learned": m,
                "learned_to_classical_clean_ratio": m["clean_rmse_ms"] / b["clean_rmse_ms"],
                "learned_to_classical_observed_ratio": m["observed_rmse_ms"] / b["observed_rmse_ms"],
                "learned_to_classical_velocity_ratio": m["velocity_rmse_m_s"] / b["velocity_rmse_m_s"]}

    return {"schema": "geophysics.m12-calibration-forward/v1", "scope": "calibration-only; exploratory diagnostic",
            "hashes": HASHES, "calibration_manifest_sha256": data["manifest_sha256"],
            "epoch": freeze["epoch"], "lambda": freeze["lambda"],
            "all": summary(np.ones(len(families), dtype=bool)),
            "families": {str(f): summary(families == f) for f in np.unique(families)},
            "acceptance_claim": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.directory), indent=2, allow_nan=False))
