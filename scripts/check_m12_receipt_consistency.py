"""Audit stored M12 evidence without training or generating additional cases."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from velocity_validation import COHORTS  # noqa: E402

METRICS = ("learned_velocity_rmse_m_s", "classical_velocity_rmse_m_s",
           "learned_oracle_rmse_ms", "classical_oracle_rmse_ms")


def check_receipt(receipt, checkpoint_bytes, source_bytes):
    """Check internal evidence consistency. This does not replay predictions."""
    def require(condition, message):
        if not condition:
            raise ValueError(message)

    def close(actual, expected, label):
        require(type(actual) in (int, float) and math.isfinite(actual)
                and math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-10), label)

    def sha(raw):
        return hashlib.sha256(raw).hexdigest()

    require(receipt.get("schema") == "caos-geophysics.m12-velocity/v1", "schema")
    require(receipt.get("checkpoint") == "m12-velocity.npz"
            and receipt.get("checkpoint_sha256") == sha(checkpoint_bytes), "checkpoint")
    require(receipt.get("code_sha256") == sha(source_bytes), "source")
    require(receipt["counts"] == {k: v[0] for k, v in COHORTS.items()}, "counts")
    require(set(receipt["split_manifests"]) == set(COHORTS)
            and set(receipt["split_hashes"]) == set(COHORTS), "split keys")
    require(set(receipt["cohorts"]) == set(COHORTS) - {"train"}, "cohort keys")
    for name, (count, seed, families, layouts) in COHORTS.items():
        manifest = receipt["split_manifests"][name]
        require(len(manifest) == count, name + " manifest count")
        digest = sha(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode())
        require(digest == receipt["split_hashes"][name], name + " manifest hash")
        for i, row in enumerate(manifest):
            family, layout = families[i % len(families)], layouts[(i // len(families)) % len(layouts)]
            require((row["seed"], row["family"], row["acquisition"], row["id"])
                    == (seed+i, family, layout, f"m12:{name}:{seed+i}:{family}:{layout}"),
                    name + " split identity")

    validation = receipt["cohorts"]["validation"]["per_record"]
    errors = sorted(row["learned_oracle_rmse_ms"] for row in validation)
    require(bool(errors), "validation empty")
    position = .95 * (len(errors)-1)
    low = math.floor(position)
    threshold = errors[low] + (position-low) * (errors[min(low+1, len(errors)-1)]-errors[low])
    close(receipt["forward_threshold_ms"], threshold, "validation threshold")
    for name, cohort in receipt["cohorts"].items():
        rows = cohort["per_record"]
        manifest = receipt["split_manifests"][name]
        require(cohort["count"] == len(rows) == len(manifest)
                and cohort["manifest_sha256"] == receipt["split_hashes"][name], name + " identity")
        for row, item in zip(rows, manifest, strict=True):
            require(row["id"] == item["id"], name + " record identity")
            require(all(type(row[k]) in (int, float) and math.isfinite(row[k]) and row[k] >= 0
                        for k in METRICS), name + " record metrics")
            require(row["forward_threshold_exceeded"] is (row["learned_oracle_rmse_ms"] > threshold),
                    name + " threshold flag")
        def aggregate(target, selected, label):
            require(target["count"] == len(selected), label + " count")
            for key in METRICS:
                close(target[key], math.fsum(r[key] for r in selected)/len(selected), label + "/" + key)
            require(target["forward_threshold_exceedances"] == sum(
                r["forward_threshold_exceeded"] for r in selected), label + " exceedances")
        aggregate(cohort, rows, name)
        for field, label in (("family", "per_family"), ("acquisition", "per_acquisition")):
            groups = cohort[label]
            require(set(groups) == {m[field] for m in manifest}, name + " group keys")
            for group, target in groups.items():
                aggregate(target, [r for r, m in zip(rows, manifest, strict=True) if m[field] == group],
                          name + "/" + group)
        for suffix, learned, classical in (
            ("velocity", METRICS[0], METRICS[1]), ("oracle", METRICS[2], METRICS[3])):
            require(cohort[classical] > 0, name + " comparator denominator")
            close(cohort[f"learned_to_classical_{suffix}_ratio"], cohort[learned]/cohort[classical],
                  name + " ratio")

    joint, ind = receipt["cohorts"]["joint_ood"], receipt["cohorts"]["id_test"]
    positive, false_positive = joint["forward_threshold_exceedances"], ind["forward_threshold_exceedances"]
    detection = receipt["ood_detection"]
    for key, value in {"joint_true_positive": positive, "joint_false_negative": joint["count"]-positive,
                       "id_false_positive": false_positive, "id_true_negative": ind["count"]-false_positive}.items():
        require(detection[key] == value, "detection/" + key)
    close(detection["joint_sensitivity"], positive/joint["count"], "sensitivity")
    close(detection["id_specificity"], 1-false_positive/ind["count"], "specificity")
    advantage = (joint["learned_to_classical_velocity_ratio"] < 1
                 and joint["learned_to_classical_oracle_ratio"] < 1)
    verdict = "supported-within-bounded-synthetic-protocol" if advantage else "failed-held-out-comparator"
    require(receipt["status"] == verdict, "scientific verdict")
    return {"receipt_consistent": True, "scientific_verdict": verdict,
            "joint_velocity_ratio": joint["learned_to_classical_velocity_ratio"],
            "joint_oracle_ratio": joint["learned_to_classical_oracle_ratio"],
            "product_acceptance": "not_assessed_by_this_check"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    receipt = json.loads((args.directory/"receipt.json").read_text(encoding="utf-8"))
    print(json.dumps(check_receipt(receipt, (args.directory/"m12-velocity.npz").read_bytes(),
                                   (ROOT/"data-pipeline/velocity_validation.py").read_bytes()), indent=2))


if __name__ == "__main__":
    main()
