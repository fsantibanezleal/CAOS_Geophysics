"""Summarize a frozen single-pilot study without retuning."""
import argparse
import json
from pathlib import Path

import run_m12_single_pilot_edges as study


def report(directory):
    freeze = json.loads((directory / "freeze.json").read_text(encoding="utf-8"))
    result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    if study.common.digest(directory / "freeze.json") != result["freeze_sha256"]:
        raise ValueError("Freeze hash mismatch")
    return {"schema": "geophysics.m12-single-pilot-summary/v1", "freeze": freeze,
            "result_sha256": study.common.digest(directory / "result.json"),
            **{k: v for k, v in result.items() if k != "cohorts"},
            "cohorts": {name: {k: v for k, v in cohort.items() if k != "records"}
                        for name, cohort in result["cohorts"].items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(report(args.study), indent=2, allow_nan=False))
