"""One-time outer scoring for a verified, frozen exact-total model."""
from datetime import datetime, timezone
from pathlib import Path
import time

import numpy as np

import magnetic_exact_freeze as freeze
import magnetic_final_refit as storage
import magnetic_inverse
from magnetic_outer_evaluation import _metric
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request
from sources import local_data_root


def evaluate_exact(raw, directory, freeze_path):
    receipt = freeze.verify_exact_freeze(raw, directory, freeze_path)
    plan = plan_geometry(parse_request(raw))
    handle = parse_request(raw)
    development = tuple(plan["partition"]["development_rows"]["data"])
    outer = tuple(plan["partition"]["outer_rows"]["data"])
    if not outer or set(outer).intersection(development):
        raise ValueError("disjoint sealed outer partition required")
    matrix_sha = receipt["identity"]["matrix_sha256"]
    # Bind the consumption to the request as well as the matrix, preventing a
    # second evaluation merely by regenerating a matrix with a new commit.
    root = (local_data_root() / "research-runs" / "m04-exact-outer").resolve()
    root.mkdir(parents=True, exist_ok=True)
    key = storage._hash(raw)
    intent, output = root / (key + ".intent.json"), root / (key + ".result.json")
    identity = {"request_sha256": key, "matrix_sha256": matrix_sha,
        "freeze_sha256": storage._hash(freeze_path.read_bytes()),
        "runner_sha256": storage._hash(Path(__file__).read_bytes()),
        "model_sha256": receipt["frozen_model_sha256"]}
    storage._write_once(intent, {"schema": "magnetic-exact-outer-intent-1", "identity": identity,
        "status": "started", "captured_at_utc": datetime.now(timezone.utc).isoformat()})
    try:
        q = np.asarray(receipt["fit"]["solver"]["q"], dtype=np.float64)
        metrics = {}
        for role, rows in (("development", development), ("outer", outer)):
            operator = magnetic_inverse.build_operator(raw, rows, deadline=float(time.monotonic()+120.))
            if operator.quantity != "exact_total_anomaly_nT" or operator.parameters != q.size:
                raise ValueError("frozen exact-total geometry mismatch")
            predicted = operator.evaluate(q)["prediction_nT"]
            doc, observed, noise = read_selected_likelihood(handle, rows, plan["identity"]["seal_sha256"])
            metrics[role] = _metric(doc, observed, predicted, noise, doc["noise"]["kind"], 1)
        body = {"schema": "magnetic-exact-outer-result-1", "status": "complete", "identity": identity,
                "metrics": metrics, "method_accepted": False, "online_admitted": False,
                "field_validation": False}
    except (ValueError, ArithmeticError, RuntimeError, OSError) as error:
        body = {"schema": "magnetic-exact-outer-result-1", "status": "failed", "identity": identity,
                "reason": type(error).__name__ + ": " + str(error)[:256], "method_accepted": False,
                "online_admitted": False, "field_validation": False}
    return storage._write_once(output, body)
