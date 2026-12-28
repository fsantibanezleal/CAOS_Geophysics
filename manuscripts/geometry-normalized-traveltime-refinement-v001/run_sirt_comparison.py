"""Post-hoc, same-pick SIRT comparison. Never changes the frozen primary study."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

PAPER = Path(__file__).resolve().parent
ROOT = PAPER.parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import velocity_validation as ray
import velocity_physics_refinement as physics

RECEIPT_HASH = "fe0697531923f24ed0dafc7fba1469eb1ba9b2459615fedce3336934b9370ae0"
SOURCE_HASHES = {
    "velocity_validation.py": "2b9ed95d3ba7b1b0f9f80167fa610640dc75c8a142dafb9f7f09791b96a1fd44",
    "velocity_physics_refinement.py": "aa85618783b014df20612e72ca0451f68e658e5dc12ebb4336d1f54259cf4b3e",
}
STEPS = (1, 5, 20, 50, 100)
COHORTS = ("id_test", "family_only", "acquisition_only", "joint_ood")


def sirt(a, observed, initial, steps):
    """Row/column normalized simultaneous update in slowness, with clipping."""
    a = np.asarray(a, dtype=np.float64)
    observed = np.atleast_2d(observed).astype(np.float64)
    initial = np.asarray(initial, dtype=np.float64)
    if (a.ndim != 2 or not all(a.shape) or observed.ndim != 2
            or observed.shape[1] != a.shape[0] or initial.shape != (a.shape[1],)
            or not isinstance(steps, (int, np.integer)) or isinstance(steps, bool)
            or not np.isfinite(initial).all()
            or np.any((initial < 1 / 4000) | (initial > 1 / 1400))):
        raise ValueError("Invalid SIRT dimensions, initial slowness or step count")
    lengths, coverage = a.sum(axis=1), a.sum(axis=0)
    if (steps < 1 or np.any(a < 0) or np.any(lengths <= 0)
            or not np.isfinite(a).all() or not np.isfinite(observed).all()):
        raise ValueError("Invalid SIRT input")
    s = np.broadcast_to(initial, (len(observed), a.shape[1])).copy()
    inverse_coverage = np.divide(1.0, coverage, out=np.zeros_like(coverage), where=coverage > 0)
    for _ in range(steps):
        s += (((observed - s @ a.T) / lengths) @ a) * inverse_coverage
        np.clip(s, 1 / 4000, 1 / 1400, out=s)
    return 1 / s


def predict(cohort, ops, steps):
    out = np.empty_like(cohort["velocity"], dtype=np.float64)
    for layout in np.unique(cohort["acquisition"]):
        ids = np.flatnonzero(cohort["acquisition"] == layout)
        values = sirt(ops[layout]["cell"], cohort["observed"][ids],
                      1 / ray.background().ravel().astype(np.float64), steps)
        out[ids] = values.reshape(-1, ray.GRID, ray.GRID)
    return out


def run():
    raw = (PAPER / "data/primary-receipt.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != RECEIPT_HASH:
        raise ValueError("Primary receipt changed")
    for name, expected in SOURCE_HASHES.items():
        if hashlib.sha256((ROOT / "data-pipeline" / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Frozen generator changed: {name}")
    primary = json.loads(raw)
    ops = ray.operators()

    def cohort(name):
        data = physics.make_cohort(name, ops)
        frozen = primary["cohorts"][name]
        if (data["manifest_sha256"] != frozen["manifest_sha256"]
                or [r["id"] for r in data["records"]] != [r["id"] for r in frozen["per_record"]]):
            raise ValueError(f"Frozen cohort mismatch: {name}")
        return data

    validation = cohort("validation")
    validation_errors = {}
    for steps in STEPS:
        pred = predict(validation, ops, steps)
        errors = np.sqrt(np.mean((pred - validation["velocity"]) ** 2, axis=(1, 2)))
        validation_errors[str(steps)] = float(errors.mean())
    selected = min(STEPS, key=lambda n: (validation_errors[str(n)], n))
    result = {"schema": "geophysics.bs1-sirt-exploratory/v1",
              "primary_receipt_sha256": RECEIPT_HASH, "source_sha256": SOURCE_HASHES,
              "candidate_iterations": list(STEPS), "validation_mean_case_rmse_m_s": validation_errors,
              "selected_iterations": selected, "cohorts": {}}
    for name in COHORTS:
        data = cohort(name)
        pred = predict(data, ops, selected)
        metrics = []
        for i, row in enumerate(data["records"]):
            q = ops[row["acquisition"]]["oracle"]
            velocity = float(np.sqrt(np.mean((pred[i] - data["velocity"][i]) ** 2)))
            time = float(1000 * np.sqrt(np.mean((q @ (1 / pred[i].ravel()) - data["observed"][i]) ** 2)))
            metrics.append({"id": row["id"], "velocity_rmse_m_s": velocity, "time_rmse_ms": time})
        frozen = primary["cohorts"][name]["per_record"]
        ratios = {}
        for j, (key, learned_key) in enumerate((
                ("velocity_rmse_m_s", "learned_velocity_rmse_m_s"),
                ("time_rmse_ms", "learned_oracle_rmse_ms"))):
            learned = np.array([r[learned_key] for r in frozen])
            baseline = np.array([r[key] for r in metrics])
            draws = np.random.default_rng(6120326 + 2 * COHORTS.index(name) + j).integers(
                0, len(metrics), size=(20000, len(metrics)))
            sampled = learned[draws].mean(axis=1) / baseline[draws].mean(axis=1)
            ratios[key] = {"learned_mean": float(learned.mean()),
                           "sirt_mean": float(baseline.mean()),
                           "ratio": float(learned.mean() / baseline.mean()),
                           "ci95": np.quantile(sampled, [0.025, 0.975]).tolist()}
        result["cohorts"][name] = {"manifest_sha256": data["manifest_sha256"], "per_case": metrics,
            "paired_ratios": ratios,
            "mean_velocity_rmse_m_s": float(np.mean([r["velocity_rmse_m_s"] for r in metrics])),
            "mean_time_rmse_ms": float(np.mean([r["time_rmse_ms"] for r in metrics]))}
    return result


def table(result):
    lines = [r"\begin{table}[htbp]\centering\small",
             r"\caption{Exploratory same-pick comparison of the frozen network against the validation-selected simultaneous ray update. Ratios above one favor SIRT.}",
             r"\label{tab:sirt}\begin{tabular}{lrr}\toprule",
             r"Cohort & Velocity ratio (95\% CI) & Time ratio (95\% CI) \\\midrule"]
    for name in COHORTS:
        row = result["cohorts"][name]["paired_ratios"]
        values = []
        for key in ("velocity_rmse_m_s", "time_rmse_ms"):
            r = row[key]
            values.append(f"{r['ratio']:.3f} [{r['ci95'][0]:.3f}, {r['ci95'][1]:.3f}]")
        lines.append(name.replace("_", " ") + " & " + " & ".join(values) + r" \\")
    return "\n".join(lines + [r"\bottomrule\end{tabular}\end{table}", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--table", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8")
    args.table.write_text(table(result), encoding="utf8")
