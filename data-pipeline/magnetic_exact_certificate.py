"""Independent terminal objective checks for frozen exact-total magnetic fits.

This certifies local first-order conditions only. It never reads outer data or
reruns optimization and makes no global or field-acceptance claim.
"""
from time import monotonic

import numpy as np

from magnetic_fit_assembly import read_selected_likelihood
from magnetic_nonlinear_objective import ExactTotalObjective
from magnetic_optimizer_adapter import MagneticRegularizer
from physical_nonlinear_optimizer import feasible_gradient


def certify(raw, fit):
    import magnetic_calibration as calibration
    import magnetic_inverse
    import magnetic_survey
    import magnetic_survey_json

    handle = magnetic_survey_json.parse_request(raw)
    plan = magnetic_survey.plan_geometry(handle)
    meta = handle.metadata()
    rows = tuple(plan["final_refit_rows"]["data"])
    if (meta["processing"]["quantity"] != "exact_total_anomaly_nT"
            or not plan["eligibility"]["local_processing"]
            or fit["fit_rows"] != list(rows) or fit["solver"]["status"] != "converged"
            or set(rows).intersection(plan["partition"]["outer_rows"]["data"])):
        raise ValueError("certificate: converged development-only exact-total fit required")
    prior = meta["prior"]
    vector = lambda key: np.asarray(prior[key]["data"], dtype=np.float64)
    lower, upper, start, reference = (vector(key) / .01 for key in
        ("lower_si", "upper_si", "start_si", "reference_si"))
    q = np.asarray(fit["solver"]["q"], dtype=np.float64)
    beta = float(fit["beta"])
    if not np.isfinite(beta) or beta <= 0:
        raise ValueError("certificate: positive finite beta required")
    penalty = fit["penalty"]
    if penalty != "l2":
        raise ValueError("certificate: only the independently scaled L2 terminal check is supported")
    feasible_gradient(q, np.zeros_like(q), lower, upper)
    operator = magnetic_inverse.build_operator(raw, rows, deadline=monotonic()+120.)
    doc, observed, noise = read_selected_likelihood(handle, rows, plan["identity"]["seal_sha256"])
    reg = MagneticRegularizer(calibration._mesh(meta), reference, vector("lengths_m"))
    objective = ExactTotalObjective(operator, reg, observed.reshape(-1),
        {"kind": doc["noise"]["kind"], "values": noise}, beta, "0"*64, "0"*64)
    value, gradient = objective.evaluate(q, return_g=True)
    _, initial = objective.evaluate(start, return_g=True)
    scale = max(1., float(np.linalg.norm(initial, np.inf)))
    limit = 1e-8 * scale
    projected = float(np.linalg.norm(feasible_gradient(q, gradient, lower, upper), np.inf))
    recorded = float(fit["solver"]["phi_engine"])
    if (not np.isfinite([value, projected, recorded]).all() or projected > limit
            or not np.isclose(value, recorded, rtol=2e-10, atol=2e-10)):
        raise ValueError("certificate: objective or projected-gradient mismatch")
    return {"schema": "magnetic-exact-terminal-check-1", "objective": float(value),
            "projected_gradient_inf": projected, "gradient_limit": float(limit),
            "global_optimum_certified": False}
