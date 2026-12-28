"""Render the retained matched-training summary without evaluating the model."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "docs/validation/m12-matched-training-1.json"
OUTPUT = HERE / "generated/matched-training-table.tex"


def render():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    if data["schema"] != "geophysics.m12-matched-training-summary/v1":
        raise ValueError("Unexpected summary schema")
    rows = []
    for key, label in (("id_test", "In distribution"), ("family_only", "Family shift"),
                       ("acquisition_only", "Acquisition shift"), ("joint_ood", "Joint shift")):
        c = data["cohorts"][key]
        rows.append(f"{label} & {c['count']} & {c['learned_to_classical_velocity_ratio']:.6f} & "
                    f"{c['learned_to_classical_oracle_ratio']:.6f} " + r"\\")
    intervals = []
    for key, label in (("velocity", "Velocity"), ("oracle_time", "Observed-pick time")):
        c = data["joint_bootstrap"][key]
        lo, hi = c["paired_percentile_95_ci"]
        intervals.append(f"{label} & {c['ratio_of_means']:.6f} & {lo:.6f} & {hi:.6f} " + r"\\")
    return "\n".join([
        r"\begin{table}[htbp]\centering\small",
        r"\caption{Learned-to-reference ratios of mean case errors for the operator-matched synthetic study, by held-out cohort and measurement space.}",
        r"\label{tab:matched-training}\begin{tabular}{lrrr}\toprule",
        r"Cohort & Cases & Velocity & Time \\ \midrule", *rows, r"\bottomrule\end{tabular}\end{table}",
        r"\begin{table}[htbp]\centering\small",
        r"\caption{Joint-shift ratios and post hoc paired percentile intervals across realizations, conditional on the selected operator-matched checkpoint.}",
        r"\label{tab:matched-intervals}\begin{tabular}{lrrr}\toprule",
        r"Metric & Ratio & Lower & Upper \\ \midrule", *intervals, r"\bottomrule\end{tabular}\end{table}", "",
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = render()
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != result:
            raise SystemExit("Matched-training tables differ from retained summary")
    else:
        OUTPUT.write_text(result, encoding="utf-8", newline="\n")
