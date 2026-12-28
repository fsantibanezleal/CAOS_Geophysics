"""Build the complete case/variant/method result index from the frozen catalog."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "data/derived/v2/catalog.json"
SHA256 = "f333943bd56bf2e44f8f7679ded4c4bc4100a64518b88398e0b30717b6b271a2"


def escape(value):
    return str(value).replace("_", r"\_\allowbreak{}").replace("%", r"\%").replace("&", r"\&")


def metric(family, method, metrics):
    if family == "mt":
        key = "log_model_rmse"
    elif family == "seismic":
        key = "model_rmse_ratio"
    elif method == "autoencoder":
        key = "reconstruction_mse"
    elif family == "joint" and method in ("joint-uncoupled", "joint", "pgi"):
        key = "independent_baseline_ratio"
    else:
        key = "baseline_ratio"
    return key, metrics.get(key)


def render():
    raw = CATALOG.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Catalog changed; review the result inventory before rebuilding")
    catalog = json.loads(raw)
    if catalog["schema"] != "inverse-earth.catalog/v2" or not catalog["complete"]:
        raise ValueError("Incomplete or unsupported catalog")
    lines = []
    for family in sorted({c["family"] for c in catalog["cases"]}):
        lines.extend([
            r"{\scriptsize\begin{longtable}{p{.23\textwidth}p{.15\textwidth}p{.13\textwidth}p{.16\textwidth}p{.08\textwidth}p{.09\textwidth}}",
            r"\caption{Frozen " + escape(family) + r" case and variant results, with the declared status and selected metric values for every method.}",
            r"\label{tab:inventory-" + family + r"}\\\toprule",
            r"Case & Variant & Method & Metric & Value & Fit WRMS \\ \midrule\endfirsthead",
            r"\toprule Case & Variant & Method & Metric & Value & Fit WRMS \\ \midrule\endhead",
        ])
        for case in catalog["cases"]:
            if case["family"] != family:
                continue
            for variant in case["variants"]:
                for name, result in variant["methods"].items():
                    m = result["metrics"]
                    key, value = metric(family, name, m)
                    fmt = lambda v: "--" if v is None else f"{float(v):.4g}"
                    lines.append(" & ".join([escape(case["id"]), escape(variant["id"]),
                        escape(name), escape(key), fmt(value),
                        fmt(m.get("active_wrms", m.get("active_component_wrms", m.get("wrms"))))]) + r" \\*")
                    lines.append(r"\multicolumn{6}{l}{\quad\scriptsize Status: " +
                                 escape(result["evaluation"]["status"]) + r"}\\")
        lines.extend([r"\bottomrule\end{longtable}}", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.write_text(render(), encoding="utf8")
