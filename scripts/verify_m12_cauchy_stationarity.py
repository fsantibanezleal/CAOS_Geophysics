"""Check retained M12 receipts without generating any new cases."""
import argparse
import json
from pathlib import Path

import numpy as np

import run_m12_cauchy_stationarity as study


def verify(directory):
    load = lambda name: json.loads((directory / name).read_text(encoding="utf-8"))
    freeze, result, rows = load("freeze.json"), load("result.json"), load("development.json")
    digest = study.common.digest
    assert result["freeze_sha256"] == digest(directory / "freeze.json")
    assert result["development_sha256"] == digest(directory / "development.json")
    assert freeze["sources"] == {p.name: digest(p) for p in study.SOURCES}
    assert freeze["splits"] == json.loads(json.dumps(study.SPLITS))
    assert len(rows) == study.SPLITS["development"][0]
    assert [r["record"]["seed"] for r in rows] == list(range(1607001, 1607049))
    assert freeze["development_manifest"] == study.common.physics.canonical_hash([r["record"] for r in rows])
    for row in rows:
        d = row["arms"]["safeguarded"]["diagnostics"]
        trace = np.asarray(d["objective_trace"])
        assert np.isfinite(trace).all() and np.all(np.diff(trace) <= 0)
        assert trace[-1] == d["objective"] and 0 <= d["updates"] <= 40
        if d["stop"] == "stationary":
            assert d["projected_step_inf"] <= 1e-7
    summary = freeze["development"]
    for arm, means in summary["means"].items():
        records = [row["arms"][arm] for row in rows]
        np.testing.assert_allclose(means["errors"], np.mean([r["errors"] for r in records], axis=0), rtol=1e-13)
        for key in ("objective", "projected_step_inf", "bound_fraction"):
            np.testing.assert_allclose(means[key], np.mean([r["diagnostics"][key] for r in records]), rtol=1e-13)
        np.testing.assert_allclose(means["clean_time_ms"], np.mean([r["clean_time_ms"] for r in records]), rtol=1e-13)
    means = summary["means"]
    for arm, comparison in summary["comparisons"].items():
        np.testing.assert_allclose(comparison["ratio"], np.array(means["safeguarded"]["errors"]) / means[arm]["errors"], rtol=1e-13)
    eligible = (means["safeguarded"]["objective"] < means["cauchy8"]["objective"] and
                all(all(r < 1 for r in summary["comparisons"][a]["ratio"]) for a in ("cauchy8", "quadratic")))
    assert freeze["pilot_eligible"] == eligible
    if not eligible:
        assert result["pilot"] is None and result["pilot_sha256"] is None
        assert not (directory / "pilot.json").exists()
    assert result["confirmation_opened"] is False and result["scientific_acceptance"] is False
    for op in result["operators"].values():
        singular = np.asarray(op["singular_values"])
        assert int(np.sum(singular > op["rank_tolerance"])) == op["rank"]
        assert op["nullity"] == op["shape"][1] - op["rank"]
    return {"development_cases": len(rows), "pilot_eligible": eligible, "confirmation_opened": False}


def summary(directory):
    verify(directory)
    freeze = json.loads((directory / "freeze.json").read_text(encoding="utf-8"))
    result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    rows = json.loads((directory / "development.json").read_text(encoding="utf-8"))
    updates = [r["arms"]["safeguarded"]["diagnostics"]["updates"] for r in rows]
    operators = {k: {"shape": v["shape"], "rank": v["rank"], "nullity": v["nullity"],
                     "rank_tolerance": v["rank_tolerance"], "largest_singular": v["singular_values"][0],
                     "smallest_singular": v["singular_values"][-1]} for k, v in result["operators"].items()}
    return {"schema": "geophysics.m12-cauchy-stationarity-summary/v1", "freeze": freeze,
            "receipt_sha256": {p.name: study.common.digest(p) for p in
                               (directory / "freeze.json", directory / "development.json", directory / "result.json")},
            "operators": operators, "updates_range": [min(updates), max(updates)],
            "pilot_opened": result["pilot"] is not None, "pilot_gate": result["pilot_gate"],
            "confirmation_opened": result["confirmation_opened"], "scientific_acceptance": False,
            "wall_seconds": result["wall_seconds"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args()
    if args.summary:
        study.common.write_once(args.summary, summary(args.study))
    else:
        print(json.dumps(verify(args.study), indent=2))
