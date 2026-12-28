"""Verify exact-total development receipts and freeze the selected refit."""
import json
from pathlib import Path

import numpy as np

import magnetic_candidate_matrix as candidates
import magnetic_exact_freeze as base
import magnetic_final_refit as storage
from magnetic_exact_calibration import _fit as fit_exact_total
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request, digest

SCHEMA = "magnetic-newton-final-refit-freeze-1"


def verify_matrix(raw, directory):
    # The existing verifier independently replays the frozen selection and checks
    # all cell hashes, partition identities and source ancestry.
    doc, selected, plan = base.verify_matrix(raw, directory)
    sources = doc["identity"]["sources"]
    repo = Path(__file__).resolve().parents[1]
    for name in ("magnetic_newton_matrix.py", "magnetic_exact_calibration.py",
                 "magnetic_bounded_newton.py", "magnetic_exact_newton.py"):
        if sources.get(name) != storage._hash((repo / "data-pipeline" / name).read_bytes()):
            raise ValueError("Newton matrix source mismatch: " + name)
    pin = repo / "docs/design/features/m04-survey-inversion/exact-newton-pins.json"
    if sources.get(pin.name) != storage._hash(pin.read_bytes()):
        raise ValueError("Newton matrix pins mismatch")
    return doc, selected, plan


def freeze_exact(raw, directory, output, *, wall_seconds=120.):
    doc, selected, plan = verify_matrix(raw, directory)
    output = storage._safe_data_path(output, must_exist=False)
    if output.parent != directory.resolve() or output.exists():
        raise ValueError("new refit receipt in matrix directory required")
    if output.name != f"final-refit-{selected['id']}.json":
        raise ValueError("output must identify the selected candidate")
    beta = float(selected["beta"])
    start = fit_exact_total(raw, -1, beta, wall_seconds=wall_seconds)
    fit = start if selected["penalty"] == "l2" else (
        fit_exact_total(raw, -1, beta, wall_seconds=wall_seconds, penalty="sparse_smallness", l2_result=start)
        if start["solver"]["status"] == "converged" else start)
    rows = plan["final_refit_rows"]["data"]
    if fit["fit_rows"] != rows or set(rows).intersection(plan["partition"]["outer_rows"]["data"]):
        raise ValueError("final refit must be development-only")
    success = fit["solver"]["status"] == "converged" and fit["penalty"] == selected["penalty"]
    receipt = {"schema": SCHEMA, "status": "converged" if success else "failed",
        "identity": {"matrix_sha256": storage._hash((directory / "matrix.json").read_bytes()),
            "product_commit": storage._current_commit(), "request_sha256": storage._hash(raw),
            "geometry_seal_sha256": plan["identity"]["seal_sha256"],
            "partition_sha256": plan["partition"]["sha256"], "selected_candidate": selected["id"],
            "selected_score": selected["score"], "runner_sha256": storage._hash(Path(__file__).read_bytes())},
        "fit": storage._jsonable(fit), "frozen_model_sha256": candidates.model_q_sha256(fit["solver"]["q"]) if success else None,
        "claims": {"model_frozen_before_outer_evaluation": success, "outer_evaluation_performed": False,
            "field_validation": False, "method_accepted": False, "online_admitted": False}}
    return storage._write_once(output, receipt)


def verify_exact_freeze(raw, directory, path):
    doc, selected, plan = verify_matrix(raw, directory)
    path = storage._safe_data_path(path, must_exist=True)
    if path.parent != directory.resolve() or path.name != f"final-refit-{selected['id']}.json":
        raise ValueError("freeze path mismatch")
    receipt = json.loads(path.read_bytes())
    identity, fit = receipt["identity"], receipt["fit"]
    if (receipt.get("schema") != SCHEMA or receipt.get("status") != "converged"
        or receipt.get("receipt_sha256") != storage._receipt_hash(receipt)
        or identity["matrix_sha256"] != storage._hash((directory / "matrix.json").read_bytes())
        or identity["request_sha256"] != storage._hash(raw)
        or identity["selected_candidate"] != selected["id"]
        or not storage._is_ancestor(identity["product_commit"], storage._current_commit())
        or identity["runner_sha256"] != storage._hash(Path(__file__).read_bytes())
        or fit["fit_rows"] != plan["final_refit_rows"]["data"] or fit["penalty"] != selected["penalty"]
        or fit["beta"] != selected["beta"] or fit["solver"]["status"] != "converged"
        or receipt["claims"]["model_frozen_before_outer_evaluation"] is not True
        or receipt["claims"]["outer_evaluation_performed"] is not False):
        raise ValueError("invalid exact-total freeze")
    model = np.asarray(fit["solver"]["q"], dtype=np.float64)
    if (model.shape != (plan["preflight"]["active_cells"],) or not np.isfinite(model).all()
        or candidates.model_q_sha256(model) != receipt["frozen_model_sha256"]):
        raise ValueError("frozen exact-total model mismatch")
    return receipt
