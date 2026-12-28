"""Bounded, safeguarded optimization of the existing M12 Cauchy edge penalty."""
import numpy as np
from scipy.linalg import cho_solve

TAU = 0.05
FLOOR = 0.15
MAX_UPDATES = 40
BACKTRACKS = 12
TOL = 1e-7


def penalty(g):
    """Integral of g * max(floor, 1/(1+(g/tau)^2)), from zero."""
    cut = TAU * np.sqrt(1 / FLOOR - 1)
    a = np.minimum(np.abs(g), cut)
    return 0.5 * TAU**2 * np.log1p((a / TAU)**2) + 0.5 * FLOOR * (g**2 - a**2)


def objective_gradient(inv, q, y):
    residual = inv.b @ q - y
    g = q[inv.j] - q[inv.i]
    w = np.maximum(FLOOR, 1 / (1 + (g / TAU)**2))
    wg = w * g
    grad = inv.b.T @ residual + 0.01 * q + inv.lam * (
        np.bincount(inv.j, wg, minlength=q.size) - np.bincount(inv.i, wg, minlength=q.size))
    value = 0.5 * (residual @ residual + 0.01 * (q @ q)) + inv.lam * penalty(g).sum()
    return float(value), grad, w


def bounds(inv):
    return 1000 * (1 / 4000 - inv.s0), 1000 * (1 / 1400 - inv.s0)


def stationarity(inv, q, grad, w):
    lo, hi = bounds(inv)
    diagonal = np.diag(inv.gram) + inv.lam * (
        np.bincount(inv.i, w, minlength=q.size) + np.bincount(inv.j, w, minlength=q.size))
    step = np.clip(q - grad / diagonal, lo, hi) - q
    return float(np.max(np.abs(step))), step


def diagnostics(inv, q, y):
    value, grad, w = objective_gradient(inv, q, y)
    residual, _ = stationarity(inv, q, grad, w)
    lo, hi = bounds(inv)
    return {"objective": value, "projected_step_inf": residual,
            "bound_fraction": float(np.mean((q <= lo + 1e-12) | (q >= hi - 1e-12)))}


def solve(inv, observed):
    """Return velocity and bounded optimization diagnostics using picks only."""
    y = inv._rhs(observed)
    rhs = inv.b.T @ y
    lo, hi = bounds(inv)
    q = np.clip(cho_solve(inv.full, rhs), lo, hi)
    trace = []
    reason = "update_cap"
    fallbacks = 0
    updates = 0
    for _ in range(MAX_UPDATES):
        value, grad, w = objective_gradient(inv, q, y)
        trace.append(value)
        residual, projected = stationarity(inv, q, grad, w)
        if residual <= TOL:
            reason = "stationary"
            break
        direction = np.clip(inv._weighted(rhs, w), lo, hi) - q
        accepted = False
        for index, candidate_direction in enumerate((direction, projected)):
            if grad @ candidate_direction >= 0:
                continue
            for k in range(BACKTRACKS):
                trial = q + (0.5**k) * candidate_direction
                trial_value = objective_gradient(inv, trial, y)[0]
                if trial_value < value:
                    q = trial
                    updates += 1
                    fallbacks += index
                    accepted = True
                    break
            if accepted:
                break
        if not accepted:
            reason = "line_search_failed"
            break
    final = diagnostics(inv, q, y)
    if final["projected_step_inf"] <= TOL:
        reason = "stationary"
    final.update({"stop": reason, "updates": updates,
                  "fallbacks": fallbacks, "objective_trace": trace + [final["objective"]]})
    return (1 / (inv.s0 + q / 1000)).reshape(16, 16), final
