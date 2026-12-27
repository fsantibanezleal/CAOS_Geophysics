"""Local exact-total development fit. Does not select or evaluate outer data."""
from time import monotonic
from pathlib import Path
import hashlib

import numpy as np

import magnetic_calibration as calibration
import magnetic_inverse
import magnetic_survey
import magnetic_survey_json
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_nonlinear_objective import ExactTotalObjective
from magnetic_bounded_gn import solve_bounded_gn
from magnetic_optimizer_adapter import MagneticRegularizer


def fit_exact_total(raw, fold_index, beta, *, wall_seconds=120.):
    if type(raw) is not bytes or type(fold_index) is not int or fold_index not in (-1, 0, 1, 2):
        raise ValueError("bounded native request and development fold required")
    if type(beta) is not float or not np.isfinite(beta) or beta <= 0:
        raise ValueError("positive finite beta required")
    if type(wall_seconds) not in (float, int) or not 0 < wall_seconds <= 120:
        raise ValueError("wall budget must be in (0,120]")
    deadline = float(monotonic() + wall_seconds)
    handle = magnetic_survey_json.parse_request(raw)
    plan = magnetic_survey.plan_geometry(handle)
    metadata = handle.metadata()
    if (not plan["eligibility"]["local_processing"]
        or metadata["processing"]["quantity"] != "exact_total_anomaly_nT"):
        raise ValueError("eligible exact-total survey required")
    rows = calibration._partition_fit_rows(plan, fold_index)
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
    import magnetic_bounded_gn
    for module in (magnetic_nonlinear_objective, physical_nonlinear_optimizer,
                   magnetic_bounded_gn):
        path = Path(module.__file__)
        inventory[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    inventory[Path(__file__).name] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    source_sha = magnetic_survey_json.digest(inventory)
    source_components = 3 * len(metadata["geometry"]["usable"]["data"])
    allocation = {"schema": "magnetic-exact-local-allocation-2", "rows": len(rows),
                  "source_components": source_components,
                  "parameters": operator.parameters, "limit_bytes": calibration.RESOURCE_LIMIT_BYTES,
                  "steps": 250, "wall_seconds": float(wall_seconds)}
    allocation_sha = magnetic_survey_json.digest(allocation)
    objective = ExactTotalObjective(operator, reg, observed.reshape(-1),
        {"kind": document["noise"]["kind"], "values": noise}, beta, source_sha, allocation_sha)
    result = solve_bounded_gn(objective, lower, upper, start, deadline=deadline, steps=250,
        resource_limit_bytes=calibration.RESOURCE_LIMIT_BYTES)
    q = result.get("q")
    prediction = None if q is None else operator.evaluate(q)["prediction_nT"]
    return {"schema": "magnetic-exact-local-fold-1", "fold_index": fold_index,
            "fit_rows": list(rows), "beta": beta, "source_inventory": inventory,
            "allocation": allocation, "objective_sha256": objective.sha256,
            "solver": result, "prediction_nT": prediction,
            "residual_observed_minus_predicted_nT": None if prediction is None else observed.reshape(-1) - prediction,
            "method_accepted": False, "outer_evaluation_performed": False}
