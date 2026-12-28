"""Adversarial checks of the stored M12 receipt, without generating cases."""
import copy
import json
from pathlib import Path

import pytest

from scripts.check_m12_receipt_consistency import check_receipt

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "models/experimental/m12-velocity-cpu-20260928"


@pytest.fixture(scope="module")
def evidence():
    return (json.loads((RUN/"receipt.json").read_text(encoding="utf-8")),
            (RUN/"m12-velocity.npz").read_bytes(),
            (ROOT/"data-pipeline/velocity_validation.py").read_bytes())


def test_real_negative_receipt_is_consistent(evidence):
    result = check_receipt(*evidence)
    assert result["scientific_verdict"] == "failed-held-out-comparator"
    assert result["joint_velocity_ratio"] > 1
    assert result["joint_oracle_ratio"] > 1


@pytest.mark.parametrize("mutation", ["verdict", "ratio", "group", "flag", "threshold", "split", "detection"])
def test_tampered_evidence_is_refused(evidence, mutation):
    original, checkpoint, source = evidence
    receipt = copy.deepcopy(original)
    joint = receipt["cohorts"]["joint_ood"]
    if mutation == "verdict":
        receipt["status"] = "supported-within-bounded-synthetic-protocol"
    elif mutation == "ratio":
        joint["learned_to_classical_velocity_ratio"] = .9
    elif mutation == "group":
        joint["per_family"]["fault"]["learned_oracle_rmse_ms"] += 1
    elif mutation == "flag":
        row = joint["per_record"][0]
        row["forward_threshold_exceeded"] = not row["forward_threshold_exceeded"]
    elif mutation == "threshold":
        receipt["forward_threshold_ms"] += 1
    elif mutation == "split":
        receipt["split_manifests"]["train"][0]["seed"] += 1
    else:
        receipt["ood_detection"]["joint_false_negative"] += 1
    with pytest.raises(ValueError):
        check_receipt(receipt, checkpoint, source)
