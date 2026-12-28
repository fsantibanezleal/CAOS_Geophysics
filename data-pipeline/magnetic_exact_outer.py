"""One-time outer scoring for a verified, frozen exact-total model."""
from datetime import datetime, timezone
import json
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


def verify_exact_outer(raw, directory, freeze_path):
    """Verify a consumed result without reading or scoring outer observations again."""
    receipt = freeze.verify_exact_freeze(raw, directory, freeze_path)
    key = storage._hash(raw)
    root = (local_data_root() / "research-runs" / "m04-exact-outer").resolve()
    records = []
    for suffix in ("intent", "result"):
        path = storage._safe_data_path(root / f"{key}.{suffix}.json", must_exist=True)
        record = json.loads(path.read_bytes())
        if record.get("receipt_sha256") != storage._receipt_hash(record):
            raise ValueError("outer receipt integrity mismatch")
        records.append(record)
    intent, result = records
    identity = intent["identity"]
    # Version-1 historical results lack a direct intent hash. New results
    # include it; retain the original identity checks for historical receipts.
    if (intent.get("schema") != "magnetic-exact-outer-intent-1"
        or result.get("schema") != "magnetic-exact-outer-result-1"
        or intent.get("status") != "started"
        or result.get("status") != "complete" or result.get("identity") != identity
        or ("intent_sha256" in result and result["intent_sha256"] != intent.get("receipt_sha256"))
        or identity.get("request_sha256") != key
        or identity.get("matrix_sha256") != receipt["identity"]["matrix_sha256"]
        or identity.get("freeze_sha256") != storage._hash(freeze_path.read_bytes())
        or identity.get("model_sha256") != receipt["frozen_model_sha256"]
        or any(result.get(k) is not False for k in ("method_accepted", "online_admitted", "field_validation"))):
        raise ValueError("outer receipt identity mismatch")
    plan = plan_geometry(parse_request(raw))
    for role in ("development", "outer"):
        metric = result["metrics"][role]
        count = len(plan["partition"][role + "_rows"]["data"])
        if (type(metric.get("n_rows")) is not int or metric["n_rows"] != count or count <= 0
            or type(metric.get("n_components")) is not int or metric["n_components"] != count
            or any(not np.isfinite(metric[name]) or metric[name] < 0.
                   for name in ("phi_d", "rms_nT", "normalized_rms"))
            or not np.isclose(metric["normalized_rms"]**2 * count, metric["phi_d"],
                              rtol=3e-12, atol=1e-12)):
            raise ValueError("invalid outer metric")
    return result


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
    intent_receipt = storage._write_once(intent, {"schema": "magnetic-exact-outer-intent-1", "identity": identity,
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
                "intent_sha256": intent_receipt["receipt_sha256"],
                "metrics": metrics, "method_accepted": False, "online_admitted": False,
                "field_validation": False}
    except (ValueError, ArithmeticError, RuntimeError, OSError) as error:
        body = {"schema": "magnetic-exact-outer-result-1", "status": "failed", "identity": identity,
                "reason": type(error).__name__ + ": " + str(error)[:256], "method_accepted": False,
                "online_admitted": False, "field_validation": False}
    return storage._write_once(output, body)
