"""Render the retained ENU1 fixed-face comparison without recomputing scores."""
from __future__ import annotations

import argparse
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "docs/validation/m04-enu1-prediction-noise.md"
OUTPUT = HERE / "generated/magnetic-noise-table.tex"
ROWS = {
    "Cells": "Cells",
    "Free cells on saved face": "Free cells on saved face",
    "Effective fit degrees of freedom": "Effective fit degrees of freedom",
    "Residual noise degrees of freedom": "Residual noise degrees of freedom",
    "RMS predicted signal SD, nT": "RMS predicted signal SD (nT)",
    "Maximum predicted signal SD, nT": "Maximum predicted signal SD (nT)",
}


def render() -> str:
    source = SOURCE.read_text(encoding="utf-8")
    rows = []
    for label, display in ROWS.items():
        matches = re.findall(r"^\| " + re.escape(label) + r" \| ([0-9.]+) \| ([0-9.]+) \|\s*$", source, re.M)
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous source row: {label}")
        a, b = matches[0]
        rows.append(f"{display} & {a} & {b} \\\\")
    return "\n".join([
        r"\begin{table}[htbp]", r"\centering\small",
        r"\caption{Fixed-face noise propagation for the two retained ENU1 development meshes, using the same training noise and validation receiver geometry.}",
        r"\label{tab:mag-noise}", r"\begin{tabular}{lrr}", r"\toprule",
        r"Quantity & Original mesh & Vertical split \\", r"\midrule", *rows,
        r"\bottomrule", r"\end{tabular}", r"\end{table}", "",
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = render()
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != result:
            raise SystemExit("Generated magnetic noise table differs")
    else:
        OUTPUT.write_text(result, encoding="utf-8", newline="\n")
