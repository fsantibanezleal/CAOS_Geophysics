"""Cancellation-resistant Armijo steps for the frozen exact-total sparse surrogate.

The objective, box, KKT tolerance and Newton subproblem are unchanged.
Only the evaluation of the objective *difference* is reformulated.
"""
from time import monotonic

import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import lsq_linear

import magnetic_bounded_newton as base
import physical_nonlinear_optimizer as native
from magnetic_nonlinear_objective import ExactTotalObjective


def difference(objective, q, candidate, gradient):
    """Exact quadratic-plus-magnitude difference, without subtracting total costs.

    For t = B + Kq, h = Kd, a = |t|, b = |t+h| and v = t.h/a,
    delta = (2*a*v + h.h)/(a+b). The nonlinear remainder delta-v is
    (h.h - v*delta)/(a+b). The linear term uses the full objective gradient.
    """
    d = candidate - q
    scaled, background, _, _, _ = objective.operator.operand_snapshot()
    kernel = scaled.reshape(objective.operator.rows, 3, objective.operator.parameters)
    total = np.einsum('nca,a->nc', kernel, q) + background
    change = np.einsum('nca,a->nc', kernel, d)
    amplitude = np.linalg.norm(total, axis=1)
    new_amplitude = np.linalg.norm(total + change, axis=1)
    if np.any(amplitude <= 0.) or np.any(new_amplitude <= 0.):
        raise ValueError('stable_difference_zero_magnitude')
    radial = np.einsum('nc,nc->n', total / amplitude[:, None], change)
    squared = np.einsum('nc,nc->n', change, change)
    denominator = amplitude + new_amplitude
    delta = (2. * amplitude * radial + squared) / denominator
    remainder = (squared - radial * delta) / denominator
    w = objective.whitener.whiten(objective.operator.evaluate(q)['prediction_nT'] - objective.observed)
    wd = objective.whitener.whiten(delta)
    wr = objective.whitener.whiten(remainder)
    result = float(gradient @ d + 2. * (w @ wr) + wd @ wd
                   + .5 * objective.beta * (d @ (objective.regularizer.hessian @ d)))
    if not np.isfinite(result):
        raise ValueError('stable_difference_nonfinite')
    return result


def workspace_bytes(n, m):
    return base.workspace_bytes(n, m) + 8 * (24*m + 8*n)


def solve(objective, lower, upper, start, budget, binding):
    if type(objective) is not ExactTotalObjective or objective.regularizer.penalty != 'sparse':
        raise TypeError('owned frozen sparse exact-total objective required')
    identity = native._preflight(objective, lower, upper, start, budget, binding)
    n, m = identity['parameter_count'], identity['observation_rows']
    workspace = workspace_bytes(n, m)
    if workspace > budget.admitted_bytes:
        raise ValueError('stable_newton_workspace')
    q, history, reason = start.copy(), [], 'iteration_cap'
    phi, gradient = objective.evaluate(q, return_g=True)
    norm = max(1., float(np.linalg.norm(gradient, np.inf)))
    try:
        for iteration in range(budget.remaining_steps + 1):
            kkt = float(np.linalg.norm(native.feasible_gradient(q, gradient, lower, upper), np.inf) / norm)
            history.append(dict(iteration=iteration, phi=phi, kkt_normalized=kkt))
            if kkt <= native.KKT_TOLERANCE:
                reason = 'kkt'
                break
            if monotonic() >= budget.deadline:
                reason = 'wall_cap'
                break
            if iteration == budget.remaining_steps:
                break
            if objective.identity() != identity:
                reason = 'state_mismatch'
                break
            exact, gn = base.dense_curvature(objective, q)
            factor, shift = base.safeguarded_factor(exact, gn)
            rhs = solve_triangular(factor, -gradient, lower=True)
            sub = lsq_linear(factor.T, rhs, bounds=(lower-q, upper-q),
                             method='bvls', tol=1e-12, max_iter=1000)
            if monotonic() >= budget.deadline:
                reason = 'wall_cap'
                break
            if not sub.success or not np.isfinite(sub.x).all():
                reason = 'quadratic_failure'
                break
            accepted = False
            for trial in range(31):
                if monotonic() >= budget.deadline:
                    break
                alpha = .5**trial
                candidate = np.clip(q + alpha*sub.x, lower, upper)
                if trial == 0:
                    candidate[sub.active_mask == -1] = lower[sub.active_mask == -1]
                    candidate[sub.active_mask == 1] = upper[sub.active_mask == 1]
                slope = float(gradient @ (candidate-q))
                if not np.isfinite(slope) or slope >= 0.:
                    continue
                change = difference(objective, q, candidate, gradient)
                if change <= 1e-4 * slope:
                    phi, gradient = objective.evaluate(candidate, return_g=True)
                    q = candidate
                    history[-1].update(alpha=alpha, shift=shift, quadratic_iterations=int(sub.nit),
                                       stable_objective_difference=change, slope=slope)
                    accepted = True
                    break
            if not accepted:
                reason = 'wall_cap' if monotonic() >= budget.deadline else 'line_search_failed'
                break
    except (ValueError, RuntimeError, ArithmeticError, np.linalg.LinAlgError):
        reason = 'engine_error'
    finally:
        objective.release_state()
    return dict(status='converged' if reason == 'kkt' else 'nonconverged', reason=reason,
                q=q, phi_engine=phi, kkt_normalized=history[-1]['kkt_normalized'] if history else None,
                iterations=max(0, len(history)-1), history=history, workspace_estimate_bytes=workspace)
