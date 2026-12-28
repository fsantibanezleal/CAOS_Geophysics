"""Resumable exact-total M04 development matrix, with sealed outer rows untouched."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from magnetic_candidate_matrix import (BETAS, FOLDS, _canonical, _jsonable, _hash,
    _receipt_with_hash, _validate_existing, _fold_metric, _score_fit, _summarize_fit,
    candidate_id, aggregate_candidates, CELL_SCHEMA)
from magnetic_exact_calibration import fit_development as fit_exact_total
from magnetic_survey_json import parse_request, digest
from magnetic_survey import plan_geometry
from sources import local_data_root


def _adapt(result):
    solved = result["solver"]
    kkt = solved.get("kkt_normalized")
    if result["penalty"] == "sparse_smallness" and solved["status"] == "converged":
        last = solved["history"][-1]
        kkt = last["projected_gradient_inf"] / max(1., last["gradient_limit"] / 1e-7)
    return {"schema": "magnetic-exact-fold-result-1", "status": solved["status"],
        "reason": solved["reason"], "fit_rows": result["fit_rows"], "model_q": solved["q"],
        "normalized_projected_kkt_inf": kkt, "normalized_projected_gradient_inf": kkt,
        "objective": {"phi_engine": solved["phi_engine"]}, "source_inventory": result["source_inventory"],
        "source_inventory_sha256": digest(result["source_inventory"]), "stages": solved.get("stages"),
        "history": solved["history"], "claims": {"method_accepted": False, "outer_evaluation_performed": False}}


def run_newton_matrix(raw, output_dir, *, wall_seconds=120., only=None):
    root = local_data_root().resolve()
    output = Path(output_dir).resolve()
    if not Path(output_dir).is_absolute() or root not in output.parents:
        raise ValueError("new matrix directory must be under the external data root")
    if type(wall_seconds) not in (int, float) or not 0 < wall_seconds <= 120:
        raise ValueError("invalid per-fit wall budget")
    handle = parse_request(raw)
    plan = plan_geometry(handle)
    if not plan["eligibility"]["local_processing"] or handle.metadata()["processing"]["quantity"] != "exact_total_anomaly_nT":
        raise ValueError("eligible exact-total survey required")
    from magnetic_exact_calibration import calibration
    here = Path(__file__).resolve()
    repo = here.parents[1]
    sources = {p.name: _hash(p.read_bytes()) for p in (here, repo/'data-pipeline/magnetic_exact_calibration.py',
        repo/'data-pipeline/magnetic_bounded_newton.py', repo/'data-pipeline/magnetic_exact_newton.py', repo/'data-pipeline/magnetic_nonlinear_objective.py',
        repo/'data-pipeline/magnetic_candidate_matrix.py', repo/'data-pipeline/magnetic_fold_score.py')}
    pin_path = repo/'docs/design/features/m04-survey-inversion/exact-newton-pins.json'
    sources[pin_path.name] = _hash(pin_path.read_bytes())
    sources.update(calibration._source_inventory(raw, plan["identity"]["seal_sha256"]))
    identity = {"product_commit": subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True).stdout.strip(), "request_sha256": _hash(raw),
        "geometry_seal_sha256": plan["identity"]["seal_sha256"], "partition_sha256": plan["partition"]["sha256"],
        "sources": sources, "wall_seconds": float(wall_seconds)}
    # Resume against the original committed source anchor when unrelated commits
    # have advanced the shared branch. All other identity fields must still match.
    from magnetic_final_refit import _is_ancestor
    existing = sorted(output.glob("beta-*-fold-*.json")) if output.exists() else []
    if existing:
        anchor = __import__("json").loads(existing[0].read_bytes())["identity"]["product_commit"]
        if not _is_ancestor(anchor, identity["product_commit"]):
            raise ValueError("matrix source anchor is not an ancestor")
        identity["product_commit"] = anchor
        _validate_existing(existing[0], identity)
    if only is not None and (type(only) is not tuple or len(only) != 2
            or type(only[0]) is not int or only[0] not in range(len(BETAS))
            or type(only[1]) is not int or only[1] not in FOLDS):
        raise ValueError("one frozen beta index and development fold required")
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, beta in enumerate(BETAS):
        for fold in FOLDS:
            if only is not None and (index, fold) != only:
                continue
            path = output / f"beta-{index:02d}-fold-{fold}.json"
            if path.exists():
                rows.append(_validate_existing(path, identity)["row"])
                continue
            l2_raw = fit_exact_total(raw, fold, float(beta), wall_seconds=wall_seconds)
            l2 = _adapt(l2_raw)
            if l2["status"] == "converged":
                sparse = _adapt(fit_exact_total(raw, fold, float(beta), wall_seconds=wall_seconds,
                    penalty="sparse_smallness", l2_result=l2_raw))
            else:
                sparse = {"status": "failed", "reason": "same_fold_l2_failed"}
            candidates = {}
            for key, penalty, fit in (("l2", "l2", l2), ("sparse", "sparse_smallness", sparse)):
                score = _score_fit(handle, fit, fold)
                candidates[key] = {"id": candidate_id(float(beta), penalty),
                    "metric": _fold_metric(fit, score, fold), "fit": _summarize_fit(fit, score)}
            row = _jsonable({"beta": float(beta), "fold": fold, "candidates": candidates})
            receipt = _receipt_with_hash({"schema": CELL_SCHEMA, "complete": True, "identity": identity, "row": row})
            temporary = path.with_suffix(".json.part")
            with temporary.open("xb") as stream:
                stream.write(_canonical(receipt) + b"\n")
            os.replace(temporary, path)
            rows.append(row)
            print(f"beta={beta:g} fold={fold} l2={l2['status']} sparse={sparse['status']}", flush=True)
    if only is not None:
        return {"cell": rows[0], "selection_performed": False, "outer_evaluation_performed": False}
    candidates, selected = aggregate_candidates(rows)
    matrix = {"schema": "magnetic-exact-development-matrix-1", "identity": identity,
        "candidates": candidates, "selected": selected,
        "cell_receipts": [{"path": p.name, "sha256": _hash(p.read_bytes())}
            for p in (output / f"beta-{i:02d}-fold-{f}.json" for i in range(len(BETAS)) for f in FOLDS)],
        "outer_evaluation_performed": False, "method_accepted": False, "online_admitted": False}
    path = output / "matrix.json"
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(_canonical(matrix) + b"\n")
    elif json.loads(path.read_bytes()) != matrix:
        raise ValueError("existing matrix differs from reconstructed receipts")
    return matrix
