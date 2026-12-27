"""Verify exact-total development receipts and freeze the selected refit."""
import json
from pathlib import Path

import numpy as np

import magnetic_candidate_matrix as candidates
import magnetic_exact_matrix as matrix
import magnetic_final_refit as storage
from magnetic_exact_fold import fit_exact_total
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request, digest

SCHEMA = "magnetic-exact-final-refit-freeze-1"


def verify_matrix(raw, directory):
    directory = storage._safe_data_path(directory, must_exist=True)
    path = directory / "matrix.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular exact-total matrix required")
    doc = json.loads(path.read_bytes())
    identity = doc["identity"]
    plan = plan_geometry(parse_request(raw))
    if (doc.get("schema") != "magnetic-exact-development-matrix-1"
        or identity.get("request_sha256") != storage._hash(raw)
        or identity.get("geometry_seal_sha256") != plan["identity"]["seal_sha256"]
        or identity.get("partition_sha256") != plan["partition"]["sha256"]
        or not storage._is_ancestor(identity["product_commit"], storage._current_commit())
        or doc.get("outer_evaluation_performed") is not False):
        raise ValueError("exact matrix source or partition mismatch")
    repo = Path(__file__).resolve().parents[1]
    for name, sha in identity["sources"].items():
        if name.endswith(".py"):
            path_source = repo / "data-pipeline" / name
            if not path_source.is_file() or storage._hash(path_source.read_bytes()) != sha:
                raise ValueError("exact matrix source changed: " + name)
    rows = []
    declarations = doc["cell_receipts"]
    if len(declarations) != len(candidates.BETAS)*len(candidates.FOLDS):
        raise ValueError("incomplete exact matrix")
    for index, declaration in enumerate(declarations):
        beta_index, fold = divmod(index, len(candidates.FOLDS))
        name = f"beta-{beta_index:02d}-fold-{fold}.json"
        cell_path = directory / name
        if (declaration["path"] != name or cell_path.is_symlink()
            or storage._hash(cell_path.read_bytes()) != declaration["sha256"]):
            raise ValueError("exact matrix cell mismatch")
        cell = candidates._validate_existing(cell_path, identity)
        row = cell["row"]
        if row["beta"] != candidates.BETAS[beta_index] or row["fold"] != fold:
            raise ValueError("exact matrix cell order mismatch")
        rows.append(row)
    scores, selected = candidates.aggregate_candidates(rows)
    if scores != doc["candidates"] or selected != doc["selected"] or selected is None:
        raise ValueError("exact matrix selection does not reproduce")
    return doc, next(row for row in scores if row["id"] == selected), plan


def freeze_exact(raw, directory, output, *, wall_seconds=120.):
    doc, selected, plan = verify_matrix(raw, directory)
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
