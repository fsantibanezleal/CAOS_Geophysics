"""Verify one source-bound M04 sparse fold receipt without rerunning its solve."""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(receipt_path: Path, request_path: Path) -> dict:
    for path, label in ((receipt_path, "receipt"), (request_path, "request")):
        _require(path.is_absolute() and path.is_file() and not path.is_symlink(),
                 f"{label} must be an absolute regular non-symlink file")
    _require(not receipt_path.resolve().is_relative_to(ROOT.resolve()),
             "receipt must remain outside the product checkout")
    _require(request_path.stat().st_size <= 8_388_608,
             "request exceeds the closed 8 MiB input limit")

    import magnetic_regularization
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    _require(type(receipt) is dict and
             receipt.get("schema") == "m04-sparse-first-fold-evidence-4",
             "unsupported sparse-fold receipt schema")
    commit = receipt.get("product_commit")
    current_commit = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    _require(type(commit) is str and len(commit) == 40,
             "receipt product commit is missing")
    ancestor = subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", commit, "HEAD"],
        check=False,
    )
    _require(ancestor.returncode == 0,
             "receipt product commit is not an ancestor of the current checkout")

    source_paths = {
        "calibration_sha256": ROOT / "data-pipeline/magnetic_calibration.py",
        "optimizer_sha256": ROOT / "data-pipeline/physical_reduced_optimizer.py",
        "physical_optimizer_sha256": ROOT / "data-pipeline/physical_original_optimizer.py",
        "physical_quadratic_sha256": ROOT / "data-pipeline/physical_original_quadratic.py",
        "profile_runner_sha256": ROOT / "scripts/profile_m04_sparse_first_fold.py",
    }
    for field, path in source_paths.items():
        _require(receipt.get(field) == _sha256(path),
                 f"receipt source hash no longer matches {path.relative_to(ROOT)}")
    _require(receipt.get("request_sha256") == _sha256(request_path),
             "receipt request hash mismatch")

    fit = receipt.get("fit")
    l2 = receipt.get("l2_start")
    _require(receipt.get("status") == "converged" and receipt.get("reason") is None,
             "sparse fold did not converge")
    _require(type(fit) is dict and fit.get("status") == "converged"
             and fit.get("reason") is None and fit.get("fold_index") == 0
             and fit.get("quantity") == "linear_tmi_nT"
             and fit.get("beta") == 0.0001
             and fit.get("start_policy") == "same_fold_same_beta_converged_l2",
             "fit identity is not the prescribed S2-A fold-0 sparse candidate")
    _require(type(l2) is dict and l2.get("status") == "converged"
             and l2.get("fold_index") == 0 and l2.get("beta") == 0.0001
             and l2.get("fit_rows") == fit.get("fit_rows")
             and l2.get("model_q_sha256") == fit.get("start_model_q_sha256")
             and type(l2.get("normalized_projected_kkt_inf")) in (int, float)
             and l2["normalized_projected_kkt_inf"] <= 1e-12,
             "same-fold, same-beta certified L2 start does not match")
    l2_audits = l2.get("terminal_audits")
    _require(type(l2_audits) is list and l2_audits,
             "same-fold L2 start has no terminal audit")
    for index, audit in enumerate(l2_audits):
        check = audit.get("check") if type(audit) is dict else None
        try:
            source_kkt = Decimal(check.get("source_normalized_kkt_upper"))
        except (InvalidOperation, TypeError, ValueError, AttributeError):
            source_kkt = Decimal("Infinity")
        _require(type(check) is dict and check.get("passed") is True
                 and check.get("check_reason") == "original_accuracy_certified"
                 and check.get("proof_basis") == "original_physical_residual_strong_convexity"
                 and check.get("inside_original_bounds") is True
                 and check.get("active_sign_pass") is True
                 and source_kkt.is_finite() and source_kkt <= Decimal("1e-12"),
                 f"L2 start terminal audit {index} fails its original-source certificate")
    _require(type(fit.get("elapsed_seconds")) in (int, float)
             and 0. < fit["elapsed_seconds"] <= 120.,
             "sparse fit exceeded its unchanged 120 second cap")

    expected_epsilons = list(magnetic_regularization.SPARSE_EPSILON_Q)
    stages = receipt.get("epsilon_stages")
    history = fit.get("history")
    _require(type(stages) is list and len(stages) == len(expected_epsilons)
             and type(history) is list and len(history) == len(expected_epsilons),
             "receipt does not contain exactly one accepted outer update per epsilon")
    audit_count = 0
    for index, (epsilon, stage, row) in enumerate(zip(expected_epsilons, stages, history)):
        _require(stage.get("epsilon_q") == epsilon and stage.get("status") == "converged"
                 and stage.get("outer_updates") == 1,
                 f"epsilon stage {index} did not converge as recorded")
        _require(row.get("epsilon_q") == epsilon and row.get("outer_iteration") == 1
                 and row.get("core_certificate") is True
                 and row.get("monotonicity_pass") is True,
                 f"accepted outer state {index} lacks its core or objective certificate")
        audits = row.get("terminal_audits")
        _require(type(audits) is list and len(audits) == 1,
                 f"accepted outer state {index} lacks exactly one terminal audit")
        audit = audits[0]
        _require(type(audit) is dict, f"terminal audit {index} is not an object")
        check = audit.get("check")
        _require(type(audit.get("certificate_sha256")) is str
                 and len(audit["certificate_sha256"]) == 64,
                 f"terminal audit {index} has no certificate digest")
        try:
            source_kkt = Decimal(check.get("source_normalized_kkt_upper"))
            residual_radius = Decimal(check.get("residual_radius_upper"))
        except (InvalidOperation, TypeError, ValueError, AttributeError):
            source_kkt, residual_radius = Decimal("Infinity"), Decimal("-Infinity")
        _require(type(check) is dict and check.get("passed") is True
                 and check.get("domain") == "original-physical-residual-strong-convexity-state-1"
                 and check.get("reason") == "original_accuracy_certified"
                 and check.get("proof_basis") == "original_physical_residual_strong_convexity"
                 and type(check.get("source_sha256")) is str
                 and len(check["source_sha256"]) == 64
                 and check.get("disposed") is True
                 and check.get("inside_original_bounds") is True
                 and check.get("active_sign_pass") is True
                 and check.get("required_normalized_kkt") == 1e-12
                 and type(check.get("normalized_exact_bound_kkt")) in (int, float)
                 and check["normalized_exact_bound_kkt"] <= 1e-12
                 and source_kkt.is_finite() and source_kkt <= Decimal("1e-12")
                 and residual_radius.is_finite() and residual_radius >= 0,
                 f"terminal audit {index} fails the independent original-source certificate")
        audit_count += 1

    _require(type(fit.get("normalized_projected_gradient_inf")) in (int, float)
             and type(fit.get("final_gradient_limit")) in (int, float)
             and fit["normalized_projected_gradient_inf"] <= fit["final_gradient_limit"],
             "final refreshed sparse projected-gradient test failed")
    costs = receipt.get("cost_profile")
    _require(type(costs) is dict and all(
        type(costs.get(name)) is dict and costs[name].get("count", 0) > 0
        for name in ("quadratic_operand_validation", "complete_line_search_certificate",
                     "magnetic_domain_check", "original_quadratic_chord_certificate")),
        "receipt lacks timed line-search and source-certificate components")
    _require(costs["original_quadratic_chord_certificate"]["total_seconds"]
             <= costs["complete_line_search_certificate"]["total_seconds"]
             and costs["complete_line_search_certificate"]["total_seconds"]
             <= fit["elapsed_seconds"],
             "nested line-search timing totals are inconsistent")
    cache = receipt.get("chord_cache_profile")
    _require(type(cache) is dict and cache.get("instances", 0) > 0
             and cache.get("hits", 0) > 0
             and cache.get("maximum_reserved_bytes", 0) <= 805306368,
             "receipt does not demonstrate bounded exact chord-cache reuse")
    claims = receipt.get("claims")
    _require(type(claims) is dict and all(value is False for value in claims.values()),
             "diagnostic fold must not claim candidate, field, method, or online acceptance")
    return {
        "receipt_sha256": _sha256(receipt_path),
        "request_sha256": receipt["request_sha256"],
        "product_commit": commit,
        "current_commit": current_commit,
        "sparse_seconds": fit["elapsed_seconds"],
        "epsilon_stages": len(stages),
        "terminal_certificates": audit_count,
        "line_search_certificates": costs["complete_line_search_certificate"]["count"],
        "line_search_certificate_seconds": costs[
            "complete_line_search_certificate"]["total_seconds"],
        "chord_certificate_seconds": costs[
            "original_quadratic_chord_certificate"]["total_seconds"],
        "chord_cache_instances": cache["instances"],
        "chord_cache_hits": cache["hits"],
        "chord_cache_maximum_reserved_bytes": cache["maximum_reserved_bytes"],
        "domain_check_seconds": costs["magnetic_domain_check"]["total_seconds"],
        "final_projected_gradient_inf": fit["normalized_projected_gradient_inf"],
        "full_method_accepted": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--request", type=Path, default=(
        ROOT / "tests/fixtures/magnetic_survey/generated/requests/S2-A-linear_tmi_nT.json"))
    args = parser.parse_args()
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        result = verify(args.receipt, args.request)
    except (OSError, RuntimeError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(2, f"M04 sparse-fold verification failed: {error}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
