"""Summarize retained ENU1 fit and validation residuals without scoring outer rows."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import replay_m04_enu1_l2 as replay


def diagnose(folder):
    from magnetic_survey import plan_geometry
    from magnetic_survey_json import parse_request
    from magnetic_fit_assembly import read_selected_likelihood

    files = replay.checked_files(folder)
    handle = parse_request(files["request.json"])
    plan = plan_geometry(handle)
    if plan["identity"]["seal_sha256"] != replay.SEAL:
        raise ValueError("Geometry seal differs")
    meta = handle.metadata()
    q = np.asarray(json.loads(files["model_q.json"]), dtype=np.float64)
    if replay.sha(q.astype("<f8").tobytes()) != replay.MODEL_SHA:
        raise ValueError("Model identity differs")
    bounds, _, _ = replay.cell_geometry(meta["geometry"]["mesh"])
    points = np.asarray(meta["geometry"]["receivers_m"]["data"]).reshape(-1, 3)
    groups = meta["acquisition"]["group_ids"]
    fold = plan["partition"]["folds"][0]
    outer = set(plan["partition"]["outer_rows"]["data"])
    result = {}
    for role in ("fit_rows", "validation_rows"):
        rows = tuple(fold[role]["data"])
        if not rows or outer.intersection(rows):
            raise ValueError("Invalid development partition")
        _, observed, sd = read_selected_likelihood(handle, rows, replay.SEAL)
        predicted = replay.physical_matrix(points[list(rows)], bounds, meta["inducing_field"]) @ q
        residual = observed - predicted

        def summary(r, p, d):
            return {"count": len(r), "mean_nT": float(np.mean(r)),
                    "rms_nT": float(np.sqrt(np.mean(r*r))),
                    "rms_in_sd": float(np.sqrt(np.mean((r/d)**2))),
                    "correlation_with_prediction": float(np.corrcoef(r, p)[0, 1])
                    if np.std(r) > 0 and np.std(p) > 0 else None}

        by_group = {}
        for group in sorted({groups[i] for i in rows}):
            mask = np.array([groups[i] == group for i in rows])
            by_group[group] = summary(residual[mask], predicted[mask], sd[:, 0][mask])
        by_height = {}
        for height in sorted(set(points[list(rows), 2])):
            mask = points[list(rows), 2] == height
            by_height[str(height)] = summary(residual[mask], predicted[mask], sd[:, 0][mask])
        result[role] = {"overall": summary(residual, predicted, sd[:, 0]),
                        "by_group": by_group, "by_receiver_height_m": by_height}
    return {"schema": "m04-enu1-development-residuals-1", "input_sha256": replay.PINS,
            "source_sha256": replay.sha(Path(__file__).read_bytes()), "geometry_seal": replay.SEAL,
            "model_sha256": replay.MODEL_SHA, "results": result,
            "outer_scored": False, "interpretation": "Descriptive residual structure only; groups and heights may be confounded."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    target = args.output.resolve()
    if not target.is_relative_to(Path("E:/_Temp").resolve()) or target.is_relative_to(ROOT):
        parser.error("output must be a new file under E:/_Temp")
    report = diagnose(args.input)
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: v["overall"] for k, v in report["results"].items()}))
