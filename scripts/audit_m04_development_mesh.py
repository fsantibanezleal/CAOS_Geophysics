"""Audit the retained mesh experiment against the production forward operator."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import experiment_m04_development_mesh as experiment
sys.path.insert(0, str(ROOT / "data-pipeline"))

DESIGN_SHA = "ff7145e239521406618fd87307bd6c8f276bc38410aa9cb09805a219109c9d1a"
REPORT_SHA = "d5bfa580ddaa8da3146af2d931775bb0f7ded522904160783467a6a793934da1"


def audit(folder):
    from magnetic_forward import ENGINE, FRAME, forward_magnetic

    def pinned(name, digest):
        raw = (folder / name).read_bytes()
        if experiment.oracle.sha(raw) != digest:
            raise ValueError(f"Retained {name} hash differs")
        return json.loads(raw)

    design = pinned("design.json", DESIGN_SHA)
    report = pinned("report.json", REPORT_SHA)
    if report["design_sha256"] != DESIGN_SHA:
        raise ValueError("Report design identity differs")
    for name, digest in design["source_sha256"].items():
        if experiment.oracle.sha((ROOT / "scripts" / name).read_bytes()) != digest:
            raise ValueError(f"Experiment source changed: {name}")
    xyz = np.array([[-710.+71.*s, -800.+145.*line, 72.+7.*(s % 4)]
                    for line in range(12) for s in range(20)])
    if experiment.oracle.sha(xyz.astype("<f8").tobytes()) != design["geometry_sha256"]:
        raise ValueError("Geometry identity differs")
    clean = sum(experiment.oracle.physical_matrix(xyz, [b], experiment.FIELD)[:, 0]*q
                for b, q in experiment.BODIES)
    observed = clean + np.random.Generator(np.random.PCG64(experiment.SEED)).normal(0., experiment.SD, len(xyz))
    if experiment.oracle.sha(observed.astype("<f8").tobytes()) != report["observed_sha256"]:
        raise ValueError("Observation identity differs")
    validation = np.asarray(design["validation_rows"])
    train = np.asarray(design["train_rows"])
    if set(train) & set(validation) or sorted([*train, *validation]) != list(range(len(xyz))):
        raise ValueError("Development partition differs")
    results = {}
    for name, factors in experiment.MESHES.items():
        q = np.asarray(json.loads((folder / (name + "-model.json")).read_text(encoding="utf-8")))
        if experiment.oracle.sha(q.astype("<f8").tobytes()) != report["results"][name]["model_sha256"]:
            raise ValueError("Model identity differs")
        widths = [np.repeat(np.asarray(w)/factor, factor) for w, factor in zip(experiment.WIDTHS, factors)]
        bounds, _, _ = experiment.geometry(factors)
        independent = experiment.oracle.physical_matrix(xyz, bounds, experiment.FIELD) @ q
        request = {"schema": "magnetic-prism-forward-request-1", "engine": ENGINE, "frame": dict(FRAME),
                   "mesh": {"origin_m": np.array(experiment.ORIGIN), "hx_m": widths[0], "hy_m": widths[1],
                            "hz_m": widths[2], "active": np.ones(len(q), dtype=bool)},
                   "receivers_m": xyz, "susceptibility_si": .01*q,
                   "inducing_field": {"amplitude_nt": experiment.FIELD["F_nT"],
                                      "inclination_deg": experiment.FIELD["I_deg"],
                                      "declination_deg": experiment.FIELD["D_deg"]}}
        production = forward_magnetic(request)["linear_tmi_nt"]
        difference = float(np.max(abs(production-independent)))
        residual = observed-production
        rms = lambda x: float(np.sqrt(np.mean(x*x)))
        score = rms(residual[validation])
        group_scores = {str(line): rms(residual[validation[validation//20 == line]])
                        for line in experiment.VALIDATION_LINES}
        results[name] = {"max_forward_difference_nT": difference, "validation_rms_nT": score,
                         "validation_line_rms_nT": group_scores,
                         "matches_report": bool(np.isclose(score, report["results"][name]["validation_rms_nT"],
                                                           rtol=1e-7, atol=1e-7)),
                         "forward_agrees": difference <= 1e-7,
                         "lower_bound_count": int(np.count_nonzero(q == 0)),
                         "upper_bound_count": int(np.count_nonzero(q == 10))}
    return {"schema": "m04-mesh-independent-audit-1", "design_sha256": DESIGN_SHA, "report_sha256": REPORT_SHA,
            "source_sha256": experiment.oracle.sha(Path(__file__).read_bytes()),
            "versions": {p: importlib.metadata.version(p) for p in ("simpeg", "geoana", "choclo", "numpy")},
            "results": results, "passed": all(r["matches_report"] and r["forward_agrees"] for r in results.values()),
            "outer_scored": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    target = args.output.resolve()
    if not target.is_relative_to(Path("E:/_Temp").resolve()) or target.is_relative_to(ROOT):
        parser.error("output must be a new file under E:/_Temp")
    result = audit(args.input)
    experiment.write_once(target, result)
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        sys.exit(2)
