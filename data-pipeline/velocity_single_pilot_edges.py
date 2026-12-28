"""Bounded one-step and iterative edge-weighting comparisons for M12."""
import numpy as np

from velocity_split_concordant_edges import Inverse

TAUS = (0.0125, 0.025, 0.05, 0.1, float("inf"))
ARMS = ("baseline", "single", "cauchy8", "tv8", "permuted")


def weights(gradient, tau, kind):
    if tau not in TAUS or kind not in ("cauchy", "tv"):
        raise ValueError("Invalid edge weighting")
    if np.isinf(tau):
        return np.ones_like(gradient)
    value = 1 / (1 + (gradient / tau) ** 2)
    return np.maximum(0.15, value if kind == "cauchy" else np.sqrt(value))


def predict(inverse: Inverse, observed, tau, arm):
    """Return velocity and final clipping fraction without access to labels."""
    if tau not in TAUS or arm not in ARMS:
        raise ValueError("Unknown arm or tau")
    y = inverse._rhs(observed)
    rhs = inverse.b.T @ y
    from scipy.linalg import cho_solve
    initial = cho_solve(inverse.full, rhs)
    velocity, clipped = inverse._velocity(initial)
    if arm == "baseline" or np.isinf(tau):
        return velocity, clipped
    iterations = 8 if arm in ("cauchy8", "tv8") else 1
    for _ in range(iterations):
        q = 1000 * (1 / velocity.ravel() - inverse.s0)
        gradient = q[inverse.j] - q[inverse.i]
        w = weights(gradient, tau, "tv" if arm == "tv8" else "cauchy")
        if arm == "permuted":
            w = w[np.random.default_rng(130712).permutation(len(w))]
        velocity, clipped = inverse._velocity(inverse._weighted(rhs, w))
    return velocity, clipped
