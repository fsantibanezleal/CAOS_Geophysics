"""Operator-matched quadratic inverse with an optional learned slowness prior."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

import velocity_validation as physics


def predict(data, ops, lam, gamma, learned_velocity=None):
    """Solve the same regularized normal equations with a learned prior term.

    q = 1000*(s-s0), B=Q/10, y=(t-Qs0)/0.01. The added term
    gamma*||q-q_learned||² uses no truth. Bounds follow the baseline's
    post-solve clipping policy, so this is not a constrained optimum.
    """
    if not np.isfinite(gamma) or gamma < 0 or not np.isfinite(lam) or lam <= 0:
        raise ValueError("invalid regularization")
    observed, labels = data["observed"], data["acquisition"]
    if gamma and (learned_velocity is None or np.shape(learned_velocity) != (len(labels), 16, 16)
                  or not np.isfinite(learned_velocity).all() or np.any(learned_velocity <= 0)):
        raise ValueError("positive finite learned velocity required")
    s0 = 1 / physics.background().ravel()
    gram = physics._difference_gram()
    result = np.empty((len(labels), 16, 16))
    for label in np.unique(labels):
        ids = np.flatnonzero(labels == label)
        a = ops[label]["oracle"]
        b = a / 10.
        y = (observed[ids] - a @ s0) / .01
        normal = b.T @ b + lam * gram + (.01 + gamma) * np.eye(256)
        rhs = b.T @ y.T
        if gamma:
            qprior = 1000 * (1 / learned_velocity[ids].reshape(len(ids), -1) - s0)
            rhs += gamma * qprior.T
        q = cho_solve(cho_factor(normal), rhs).T
        slowness = np.clip(s0 + q / 1000., 1 / 4000., 1 / 1400.)
        result[ids] = (1 / slowness).reshape(-1, 16, 16)
    return result
