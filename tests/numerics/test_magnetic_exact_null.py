"""Exact-total null and coverage controls exercise different contracts."""
import hashlib
from pathlib import Path
import struct

import numpy as np
import pytest

from magnetic_exact_fold import fit_exact_total
from magnetic_survey import plan_geometry
from magnetic_survey_json import InputError, canonical, parse_request


def test_complete_geometry_exact_null_and_separate_coverage_refusal():
    import json
    root = Path(__file__).resolve().parents[2] / "tests/fixtures/magnetic_survey/generated/requests"
    doc = json.loads((root / "S2-A-exact_total_anomaly_nT.json").read_bytes())
    doc["source"]["id"] = "synthetic-exact-null-complete"
    doc["source"]["citation"] = "Authored zero-source, noiseless realization on complete S2 geometry"
    values = [0.] * len(doc["observations"]["values"]["data"])
    sha = hashlib.sha256(b"".join(struct.pack("<d", value) for value in values)).hexdigest()
    doc["observations"]["values"]["data"] = values
    doc["observations"]["values"]["sha256"] = sha
    doc["observations"]["values_sha256"] = sha
    source = canonical({"row_ids": doc["acquisition"]["row_ids"], "values": values,
                        "control": "exact-null-complete-1"})
    original = hashlib.sha256(source).hexdigest()
    doc["source"]["original_sha256"] = original
    doc["source"]["original_bytes"] = len(source)
    doc["processing"]["nodes"][0]["input_sha256"] = original
    doc["processing"]["nodes"][0]["output_sha256"] = sha
    raw = canonical(doc)
    assert len(plan_geometry(parse_request(raw))["final_refit_rows"]["data"]) == 216
    fit = fit_exact_total(raw, -1, 1000.)
    assert fit["solver"]["status"] == "converged"
    assert fit["solver"]["iterations"] == 0
    np.testing.assert_array_equal(fit["solver"]["q"], np.zeros(528))
    np.testing.assert_array_equal(fit["prediction_nT"], np.zeros(216))
    deficient = (root / "S2-F-exact_total_anomaly_nT.json").read_bytes()
    with pytest.raises(InputError, match="twelve indivisible"):
        plan_geometry(parse_request(deficient))
