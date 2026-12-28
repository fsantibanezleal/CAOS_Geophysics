"""Verify retained spectral receipts and metrics without generating cases."""
import argparse
import json
from pathlib import Path

import numpy as np

import run_m12_observable_spectral as study


def verify(directory):
    load = lambda n: json.loads((directory / n).read_text(encoding="utf-8"))
    freeze, result = load("freeze.json"), load("result.json")
    assert freeze["sources"] == {p.name: study.common.digest(p) for p in study.SOURCES}
    assert freeze["splits"] == json.loads(json.dumps(study.SPLITS))
    for name in ("freeze.json", "development.json", "pilot.json"):
        assert result["receipts"][name] == study.common.digest(directory / name)
    for split in ("development", "pilot"):
        rows = load(split + ".json")
        count, start, families, layouts = study.SPLITS[split]
        assert len(rows) == count
        for i, row in enumerate(rows):
            rec = row["record"]
            assert rec["seed"] == start + i and rec["family"] == families[i % len(families)]
            assert rec["layout"] == layouts[(i // len(families)) % len(layouts)]
            a = row["arms"]
            assert a["quadratic"]["components"]["null_squared"] == a["spectral"]["components"]["null_squared"]
            assert 0 <= a["spectral"]["retained"] <= freeze["operators"][rec["layout"]]["rank"]
            for arm in a.values():
                assert np.isfinite(arm["errors"]).all() and 0 <= arm["clipped_fraction"] <= 1
        # Recalculate all aggregates, including the paired pilot intervals.
        assert study.summarize(rows, intervals=split == "pilot") == result["summaries"][split]
    comparisons = result["summaries"]["pilot"]["comparisons"]
    gate = all(all(r < 1 for r in comparisons[a]["ratio"]) and all(ci[1] < 1 for ci in comparisons[a]["ci95"])
               for a in ("quadratic", "cauchy8"))
    assert result["pilot_gate"] == gate and result["confirmation_opened"] is False
    assert result["scientific_acceptance"] is False
    return {"schema": "geophysics.m12-observable-spectral-summary/v1", "freeze": freeze,
            "receipt_sha256": {**result["receipts"], "result.json": study.common.digest(directory / "result.json")},
            "summaries": result["summaries"], "pilot_gate": gate, "confirmation_opened": False,
            "scientific_acceptance": False, "wall_seconds": result["wall_seconds"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args()
    receipt = verify(args.study)
    if args.summary:
        study.common.write_once(args.summary, receipt)
    print(json.dumps({k: receipt[k] for k in ("pilot_gate", "confirmation_opened")}, indent=2))
