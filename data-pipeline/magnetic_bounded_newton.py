"""Safeguarded bound-constrained Newton steps for the frozen exact-total objective."""
from time import monotonic

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import lsq_linear

import physical_nonlinear_optimizer as native


def workspace_bytes(n, m):
    if type(n) is not int or type(m) is not int or not 1 <= n <= 2048 or not 1 <= m <= 4096:
        raise ValueError('newton_dimensions')
    return 8 * (24*n*n + 20*m*n + 128*n + 32*m)


def dense_curvature(objective, q):
    """Return exact and GaussÃ¢â‚¬â€œNewton Hessians of the unchanged scalar objective."""
    state = objective.operator.evaluate(q)
    jac = objective.whitener.whiten(state['jacobian_nT_per_q'])
    residual = state['prediction_nT'] - objective.observed
    precision_residual = objective.whitener.precision(residual)
    scaled, background, _, _, _ = objective.operator.operand_snapshot()
    m, n = objective.operator.rows, objective.operator.parameters
    kernel = scaled.reshape(m, 3, n)
    total = np.einsum('nca,a->nc', kernel, q) + background
    amplitude = np.linalg.norm(total, axis=1)
    if np.any(amplitude <= 0.) or not np.isfinite(amplitude).all():
        raise ValueError('newton_zero_magnitude')
    unit = total / amplitude[:, None]
    weights = precision_residual / amplitude
    projected = np.einsum('nc,nca->na', unit, kernel)
    flat = kernel.reshape(3*m, n)
    correction = 2 * (flat.T @ (np.repeat(weights, 3)[:, None] * flat)
                      - projected.T @ (weights[:, None] * projected))
    gn = 2 * (jac.T @ jac) + objective.beta * objective.regularizer.hessian.toarray()
    exact = gn + correction
    if not np.isfinite(exact).all() or not np.isfinite(gn).all():
        raise ValueError('newton_nonfinite_curvature')
    return (exact + exact.T) * .5, (gn + gn.T) * .5


def safeguarded_factor(exact, gn):
    """Shift indefinite exact curvature in GN diagonal units, then fall back to GN."""
    scale = np.diag(gn).copy()
    if not np.isfinite(scale).all() or np.any(scale <= 0.):
        raise ValueError('newton_nonpositive_scale')
    for shift in (0., 1e-6, 1e-5, 1e-4, 1e-3, .01, .1, 1., 10., 100., 1000.):
        matrix = exact.copy()
        matrix.flat[::len(scale)+1] += shift * scale
        try:
            return cholesky(matrix, lower=True, check_finite=True), shift
        except np.linalg.LinAlgError:
            continue
    return cholesky(gn, lower=True, check_finite=True), None


def derivative_audit(objective, q, lower, upper):
    """Directional central differences on the fit rows only, inside the box."""
    room = np.minimum(q - lower, upper - q)
    direction = np.sin(np.arange(1, len(q) + 1, dtype=np.float64))
    direction[room <= 1e-8] = 0.
    size = float(np.linalg.norm(direction))
    if size == 0.:
        raise ValueError('newton_no_interior_derivative_direction')
    direction /= size
    used = np.abs(direction) > 0.
    h = min(1e-4, .25 * float(np.min(room[used] / np.abs(direction[used]))))
    phi, grad = objective.evaluate(q, return_g=True)
    plus, gp = objective.evaluate(q + h*direction, return_g=True)
    minus, gm = objective.evaluate(q - h*direction, return_g=True)
    analytic = float(grad @ direction)
    numerical = (plus - minus) / (2*h)
    exact, _ = dense_curvature(objective, q)
    hv = exact @ direction
    native_hv = objective.exact_hessian(q) @ direction
    fd_hv = (gp - gm) / (2*h)
    gradient_error = abs(analytic - numerical) / max(1., abs(analytic), abs(numerical))
    hessian_error = float(np.linalg.norm(hv - fd_hv) / max(1., np.linalg.norm(hv), np.linalg.norm(fd_hv)))
    operator_error = float(np.linalg.norm(hv - native_hv) / max(1., np.linalg.norm(hv)))
    if max(gradient_error, hessian_error, operator_error) > 2e-4:
        raise ValueError('newton_derivative_audit_failed')
    return dict(step=h, directional_gradient_relative_error=gradient_error,
                directional_hessian_relative_error=hessian_error, native_hessian_relative_error=operator_error)



def solve(objective, lower, upper, start, budget, binding):
    from magnetic_nonlinear_objective import ExactTotalObjective
    if type(objective) is not ExactTotalObjective:
        raise TypeError('owned exact-total objective required')
    identity = native._preflight(objective, lower, upper, start, budget, binding)
    n, m = identity['parameter_count'], identity['observation_rows']
    workspace = workspace_bytes(n, m)
    if workspace > budget.admitted_bytes:
        raise ValueError('newton_workspace')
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
            exact, gn = dense_curvature(objective, q)
            factor, shift = safeguarded_factor(exact, gn)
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
                chord = candidate - q
                slope = float(gradient @ chord)
                if not np.isfinite(slope) or slope >= 0.:
                    continue
                value = objective.evaluate(candidate)
                if value - phi <= 1e-4 * slope:
                    phi, gradient = objective.evaluate(candidate, return_g=True)
                    if phi != value:
                        reason = 'state_mismatch'
                        break
                    q = candidate
                    history[-1].update(alpha=alpha, shift=shift, quadratic_iterations=int(sub.nit))
                    accepted = True
                    break
            if not accepted:
                if reason != 'state_mismatch':
                    reason = 'wall_cap' if monotonic() >= budget.deadline else 'line_search_failed'
                break
    except (ValueError, RuntimeError, ArithmeticError, np.linalg.LinAlgError):
        reason = 'engine_error'
    finally:
        objective.release_state()
    return dict(status='converged' if reason == 'kkt' else 'nonconverged', reason=reason,
        q=q, phi_engine=phi, kkt_normalized=history[-1]['kkt_normalized'] if history else None,
        iterations=max(0, len(history)-1), history=history, workspace_estimate_bytes=workspace)
