"""Reproduce the report table from the pinned development receipts only."""
import argparse
import hashlib
import json
from pathlib import Path

PINNED = {
    "matrix.json": "04679eadc684c1a7414cbf21ac2ee7328cc4e4987bbe9141f01a1ba39ef0a980",
    "final-refit-beta-1000-l2.json": "a1334fc1d98f611453a907771ae8b6fd6a8a85c56fb8288f9a79872e965d2b03",
}


def render(root):
    receipts = {}
    for name, expected in PINNED.items():
        raw = (root / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"development receipt hash mismatch: {name}")
        receipts[name] = json.loads(raw)
    matrix = receipts["matrix.json"]
    candidates = matrix["candidates"]
    rows = []
    for penalty, label in (("l2", r"$L^2$"), ("sparse_smallness", "Sparse smallness")):
        subset = [c for c in candidates if c["penalty"] == penalty]
        folds = [f for c in subset for f in c["folds"]]
        rows.append(f"{label} & {sum(f['status'] == 'converged' for f in folds)}"
                    f" / {len(folds)} & {sum(c['status'] == 'complete' for c in subset)}"
                    f" / {len(subset)} " + r"\\")
    selected = next(c for c in candidates if c["id"] == matrix["selected"])
    if selected["id"] != "beta-1000-l2" or selected["status"] != "complete":
        raise ValueError("unexpected selected candidate")
    for f in selected["folds"]:
        rows.append(f"Selected fold {f['fold']} & {f['rms_nT']:.4f} nT RMS"
                    f" & {f['normalized_rms']:.4f} normalized RMS " + r"\\")
    return ("\\begin{table}[htbp]\n\\centering\n"
            "\\caption{Convergence counts for the authored exact-total development matrix and validation errors of the selected quadratic model. Sparse failures are excluded from selection.}\n"
            "\\label{tab:mag-newton}\n\\begin{tabular}{lll}\n\\toprule\n"
            "Candidate group & Converged folds & Complete candidates \\\\\n\\midrule\n"
            + "\n".join(rows[:2]) + "\n\\midrule\n"
            "Selected model & Error & Error relative to noise \\\\\n"
            + "\n".join(rows[2:]) + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True,
                        help="Directory containing the pinned Newton matrix and refit")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = Path(__file__).parent / "generated" / "m04-newton-table.tex"
    content = render(args.data_root)
    if args.check:
        if output.read_text(encoding="utf-8") != content:
            raise SystemExit("generated table differs")
    else:
        output.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
