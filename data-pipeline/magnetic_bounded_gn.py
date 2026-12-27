"""Dense bound-constrained Gauss–Newton candidate for exact-total surveys.

Each step solves the physical GN quadratic on the original box by bounded
linear least squares. The actual nonlinear objective determines acceptance.
This local candidate does not provide a global optimality certificate.
"""
from time import monotonic

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import lsq_linear

from physical_nonlinear_optimizer import feasible_gradient


def solve_bounded_gn(objective, lower, upper, start, *, deadline, steps, resource_limit_bytes):
    from magnetic_nonlinear_objective import ExactTotalObjective
    if type(objective) is not ExactTotalObjective:
        raise TypeError("owned exact-total objective required")
    n, m = objective.operator.parameters, objective.operator.rows
    if (type(steps) is not int or not 0 <= steps <= 250 or not np.isfinite(deadline)
        or type(resource_limit_bytes) is not int or resource_limit_bytes <= 0):
        raise ValueError("bounded native budget required")
    # Dense Hessian, factor, least-squares work arrays and Jacobian temporaries.
    # This is an admission estimate, not a measurement of process RSS.
    workspace = 8 * (16*n*n + 12*m*n + 32*n + 16*m)
    if workspace > resource_limit_bytes:
        raise ValueError("dense GN workspace exceeds resource limit")
    for v in (lower, upper, start):
        if type(v) is not np.ndarray or v.dtype != np.float64 or v.shape != (n,) or not np.isfinite(v).all():
            raise ValueError("finite native box and start required")
    if np.any(lower >= upper) or np.any(start < lower) or np.any(start > upper):
        raise ValueError("feasible original box and start required")
    q = start.copy()
    phi, gradient = objective.evaluate(q, return_g=True)
    norm = max(1., float(np.linalg.norm(gradient, np.inf)))
    history, reason = [], "iteration_cap"
    for iteration in range(steps + 1):
        kkt = float(np.linalg.norm(feasible_gradient(q, gradient, lower, upper), np.inf) / norm)
        history.append({"iteration": iteration, "phi": phi, "kkt_normalized": kkt})
        if kkt <= 1e-8:
            reason = "kkt"
            break
        if monotonic() >= deadline:
            reason = "wall_cap"
            break
        if iteration == steps:
            break
        jac = objective.whitener.whiten(objective.operator.evaluate(q)["jacobian_nT_per_q"])
        hessian = 2. * (jac.T @ jac) + objective.beta * objective.regularizer.hessian.toarray()
        try:
            factor = cholesky(hessian, lower=True, check_finite=True)
            rhs = solve_triangular(factor, -gradient, lower=True)
            sub = lsq_linear(factor.T, rhs, bounds=(lower-q, upper-q), method="bvls",
                             tol=1e-12, max_iter=1000)
        except (ValueError, np.linalg.LinAlgError):
            reason = "quadratic_failure"
            break
        if monotonic() >= deadline:
            reason = "wall_cap"
            break
        if not sub.success or not np.isfinite(sub.x).all():
            reason = "quadratic_failure"
            break
        direction = sub.x
        accepted = False
        for trial in range(31):
            if monotonic() >= deadline:
                break
            alpha = .5**trial
            candidate = np.clip(q + alpha*direction, lower, upper)
            if trial == 0:
                # BVLS identifies the exact active constraints of its solution.
                # Addition can otherwise leave a bound one ulp inside the box.
                candidate[sub.active_mask == -1] = lower[sub.active_mask == -1]
                candidate[sub.active_mask == 1] = upper[sub.active_mask == 1]
            chord = candidate-q
            slope = float(gradient @ chord)
            if slope >= 0. or not np.any(chord):
                continue
            value = objective.evaluate(candidate)
            if value-phi <= 1e-4*slope:
                q = candidate
                phi, gradient = objective.evaluate(q, return_g=True)
                accepted = True
                history[-1].update(alpha=alpha, quadratic_iterations=int(sub.nit))
                break
        if not accepted:
            reason = "wall_cap" if monotonic() >= deadline else "line_search_failed"
            break
    return {"status": "converged" if reason == "kkt" else "nonconverged", "reason": reason,
            "q": q, "phi_engine": phi, "kkt_normalized": kkt, "iterations": len(history)-1,
            "history": history, "workspace_estimate_bytes": workspace}
