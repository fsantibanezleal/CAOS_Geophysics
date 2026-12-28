"""Source-bound Newton exact-total development and gated final-refit fitting."""
from time import monotonic
from pathlib import Path
import hashlib

import numpy as np

import magnetic_calibration as calibration
import magnetic_inverse
import magnetic_survey
import magnetic_survey_json
import magnetic_regularization
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_nonlinear_objective import ExactTotalObjective
from magnetic_optimizer_adapter import MagneticRegularizer
import magnetic_bounded_newton as newton
import magnetic_exact_newton as pinned
import physical_nonlinear_optimizer as native


def solve_newton_surrogate(objective, lower, upper, start, *, deadline, steps, resource_limit_bytes):
    # Same original box, step and shared wall budgets as the fixed-epsilon policy.
    budget = native.NonlinearBudget(deadline, steps, resource_limit_bytes,
                                     resource_limit_bytes, objective.allocation)
    binding = native.NonlinearBinding('physical_nonlinear_optimizer.solve_bounded_nonlinear',
        native.SOURCE_SHA256, native.VENDOR_SOURCE_SHA256, objective.source,
        native.RUNTIME_EPOCH, native.POLICY)
    return newton.solve(objective, lower, upper, start, budget, binding)


def _fit(raw, fold_index, beta, *, wall_seconds=120., l2_result=None, penalty="l2"):
    if type(raw) is not bytes or type(fold_index) is not int or fold_index not in (-1, 0, 1, 2):
        raise ValueError("bounded native request and development fold required")
    if type(beta) is not float or not np.isfinite(beta) or beta <= 0:
        raise ValueError("positive finite beta required")
    if type(wall_seconds) not in (float, int) or not 0 < wall_seconds <= 120:
        raise ValueError("wall budget must be in (0,120]")
    if penalty not in ("l2", "sparse_smallness"):
        raise ValueError("unsupported penalty")
    pin_sha, _, _ = pinned.verify_pins()
    deadline = float(monotonic() + wall_seconds)
    handle = magnetic_survey_json.parse_request(raw)
    plan = magnetic_survey.plan_geometry(handle)
    metadata = handle.metadata()
    if (not plan["eligibility"]["local_processing"]
        or metadata["processing"]["quantity"] != "exact_total_anomaly_nT"):
        raise ValueError("eligible exact-total survey required")
    rows = calibration._partition_fit_rows(plan, fold_index)
    n = int(np.count_nonzero(metadata["geometry"]["mesh"]["active"]["data"]))
    base_bytes = 8 * (24 * len(metadata["geometry"]["usable"]["data"]) * n + 256*n + 32*len(rows))
    admitted = base_bytes + newton.workspace_bytes(n, len(rows))
    if admitted > calibration.RESOURCE_LIMIT_BYTES:
        raise ValueError("newton_total_workspace")
    operator = magnetic_inverse.build_operator(raw, rows, deadline=deadline)
    document, observed, noise = read_selected_likelihood(
        handle, tuple(int(i) for i in rows), plan["identity"]["seal_sha256"])
    prior = metadata["prior"]
    vector = lambda key: np.asarray(prior[key]["data"], dtype=np.float64)
    lower, upper, start = (vector(key) / .01 for key in ("lower_si", "upper_si", "start_si"))
    reg = MagneticRegularizer(calibration._mesh(metadata), vector("reference_si") / .01,
                              vector("lengths_m"))
    inventory = calibration._source_inventory(raw, plan["identity"]["seal_sha256"])
    import magnetic_nonlinear_objective
    import physical_nonlinear_optimizer
    import magnetic_bounded_newton
    for module in (magnetic_nonlinear_objective, physical_nonlinear_optimizer,
                   magnetic_bounded_newton, pinned):
        path = Path(module.__file__)
        inventory[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    inventory[Path(__file__).name] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    inventory["exact_newton_pins_sha256"] = pin_sha
    source_sha = magnetic_survey_json.digest(inventory)
    source_components = 3 * len(metadata["geometry"]["usable"]["data"])
    allocation = {"schema": "magnetic-exact-newton-allocation-1", "rows": len(rows),
                  "source_components": source_components,
                  "parameters": operator.parameters, "limit_bytes": calibration.RESOURCE_LIMIT_BYTES,
                  "admitted_estimate_bytes": admitted, "solver": "safeguarded-exact-newton-bvls-1",
                  "steps": 250, "wall_seconds": float(wall_seconds)}
    allocation_sha = magnetic_survey_json.digest(allocation)
    objective = ExactTotalObjective(operator, reg, observed.reshape(-1),
        {"kind": document["noise"]["kind"], "values": noise}, beta, source_sha, allocation_sha)
    if penalty == "l2":
        if l2_result is not None:
            raise ValueError("L2 does not accept a warm-start receipt")
        result = solve_newton_surrogate(objective, lower, upper, start, deadline=deadline, steps=250,
            resource_limit_bytes=calibration.RESOURCE_LIMIT_BYTES)
    else:
        if (type(l2_result) is not dict or l2_result.get("schema") != "magnetic-exact-local-fold-1"
            or l2_result.get("penalty") != "l2" or l2_result.get("fold_index") != fold_index
            or l2_result.get("beta") != beta or l2_result.get("source_inventory") != inventory
            or l2_result.get("solver", {}).get("status") != "converged"):
            raise ValueError("converged same-source, fold and beta L2 receipt required")
        start = l2_result["solver"]["q"].copy()
        result = _fit_sparse(operator, reg, observed.reshape(-1),
            {"kind": document["noise"]["kind"], "values": noise}, beta, source_sha,
            allocation_sha, vector("reference_si") / .01, vector("lengths_m"),
            calibration._mesh(metadata), lower, upper, start, deadline)
    q = result.get("q")
    prediction = None if q is None else operator.evaluate(q)["prediction_nT"]
    return {"schema": "magnetic-exact-local-fold-1", "fold_index": fold_index,
            "fit_rows": list(rows), "beta": beta, "penalty": penalty, "source_inventory": inventory,
            "allocation": allocation, "objective_sha256": objective.sha256,
            "solver": result, "prediction_nT": prediction,
            "residual_observed_minus_predicted_nT": None if prediction is None else observed.reshape(-1) - prediction,
            "method_accepted": False, "outer_evaluation_performed": False}


def fit_development(raw, fold_index, beta, *, wall_seconds=120., l2_result=None, penalty="l2"):
    if type(fold_index) is not int or fold_index not in (0, 1, 2):
        raise ValueError("development fold required")
    from magnetic_candidate_matrix import BETAS
    if type(beta) is not float or beta not in BETAS:
        raise ValueError("frozen beta required")
    return _fit(raw, fold_index, beta, wall_seconds=wall_seconds, l2_result=l2_result, penalty=penalty)


def _fit_sparse(operator, reg, observed, noise, beta, source_sha, allocation_sha,
                reference, lengths, mesh, lower, upper, start, deadline):
    """Fixed-epsilon IRLS with nonlinear bounded GN surrogate solves."""
    from time import monotonic
    from physical_nonlinear_optimizer import feasible_gradient
    q = start.copy()
    history, stages = [], []
    reason = None
    limit = calibration.RESOURCE_LIMIT_BYTES
    for epsilon in magnetic_regularization.SPARSE_EPSILON_Q:
        stage_start = len(history)
        converged = False
        for update in range(20):
            if monotonic() >= deadline:
                reason = "wall_cap"
                break
            frozen = MagneticRegularizer(mesh, reference, lengths, "sparse", float(epsilon), q)
            objective = ExactTotalObjective(operator, frozen, observed, noise, beta, source_sha, allocation_sha)
            initial = objective.evaluate(q, return_g=True)[1]
            gradient_limit = 1e-7 * max(1., float(np.linalg.norm(initial, np.inf)))
            previous = frozen.source.evaluate_sparse(q, float(epsilon))
            previous_phi = objective.components(q)["phi_d"] + beta * previous["true_fixed_epsilon_psi"]
            solved = solve_newton_surrogate(objective, lower, upper, q, deadline=deadline, steps=250,
                                      resource_limit_bytes=limit)
            if solved["status"] != "converged":
                reason = "inner_" + solved["reason"]
                break
            candidate = solved["q"]
            refreshed = frozen.source.evaluate_sparse(candidate, float(epsilon))
            phi_d, surrogate_gradient = objective.evaluate(candidate, return_g=True)
            true_gradient = (surrogate_gradient - beta * frozen.evaluate(candidate)["gradient_q"]
                             + beta * refreshed["true_gradient_q"])
            projected = feasible_gradient(candidate, true_gradient, lower, upper)
            gradient = float(np.linalg.norm(projected, np.inf))
            phi = objective.components(candidate)["phi_d"] + beta * refreshed["true_fixed_epsilon_psi"]
            allowance = 64. * np.finfo(np.float64).eps * max(1., abs(previous_phi), abs(phi))
            relative = float(np.linalg.norm(candidate-q, np.inf) / max(1., np.linalg.norm(candidate, np.inf)))
            history.append({"epsilon_q": float(epsilon), "update": update+1, "true_objective": float(phi),
                "previous_true_objective": float(previous_phi), "model_relative": relative,
                "projected_gradient_inf": gradient, "gradient_limit": gradient_limit,
                "inner_iterations": solved["iterations"], "monotonicity_pass": bool(phi <= previous_phi+allowance)})
            if not np.isfinite([phi, gradient, relative]).all() or phi > previous_phi+allowance:
                reason = "true_objective_increased_or_nonfinite"
                break
            q = candidate.copy()
            if relative <= 1e-5 and gradient <= gradient_limit:
                converged = True
                break
        stages.append({"epsilon_q": float(epsilon), "updates": len(history)-stage_start,
                       "status": "converged" if converged else "failed"})
        if not converged:
            reason = reason or "irls_iteration_cap"
            break
    return {"status": "converged" if reason is None else "nonconverged", "reason": reason or "irls_kkt",
            "q": q, "iterations": len(history), "history": history, "stages": stages,
            "kkt_normalized": None, "phi_engine": history[-1]["true_objective"] if history else None}
