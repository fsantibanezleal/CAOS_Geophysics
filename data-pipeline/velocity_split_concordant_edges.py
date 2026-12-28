"""Split-concordant regularization for the bounded synthetic M12 study."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

import velocity_validation as physics

TAUS = (0.025, 0.05, 0.1, float("inf"))
FLOOR = 0.15


class Inverse:
    """Cache geometry-dependent terms; inference accepts picks and layout only."""
    def __init__(self, matrix, lam):
        self.matrix = np.asarray(matrix, dtype=np.float64)
        if self.matrix.shape != (128, 256) or not np.isfinite(self.matrix).all() or lam <= 0:
            raise ValueError("Expected finite 128 by 256 operator and positive lambda")
        self.lam = lam
        self.s0 = 1 / physics.background().ravel()
        self.b = self.matrix / 10
        grid = np.arange(256).reshape(16, 16)
        self.i = np.concatenate((grid[:, :-1].ravel(), grid[:-1, :].ravel()))
        self.j = np.concatenate((grid[:, 1:].ravel(), grid[1:, :].ravel()))
        self.gram = self.b.T @ self.b + 0.01 * np.eye(256)
        self.full = cho_factor(self.gram + lam * physics._difference_gram())
        self.halves = []
        for offset in (0, 1):
            b = self.b[offset::2] * np.sqrt(2)
            factor = cho_factor(b.T @ b + lam * physics._difference_gram() + 0.01 * np.eye(256))
            self.halves.append((b, factor))

    def _rhs(self, observed):
        t = np.asarray(observed, dtype=np.float64)
        if t.shape != (128,) or not np.isfinite(t).all() or np.any(t <= 0):
            raise ValueError("Expected 128 finite positive travel times")
        return (t - self.matrix @ self.s0) / 0.01

    def _velocity(self, q):
        s = self.s0 + q / 1000
        clipped = np.clip(s, 1 / 4000, 1 / 1400)
        return (1 / clipped).reshape(16, 16), float(np.mean(s != clipped))

    def _pilot(self, y):
        full = cho_solve(self.full, self.b.T @ y)
        halves = []
        for offset, (b, factor) in enumerate(self.halves):
            q = cho_solve(factor, b.T @ (y[offset::2] * np.sqrt(2)))
            # Use the same clipped physical model as the full baseline.
            v, _ = self._velocity(q)
            halves.append(1000 * (1 / v.ravel() - self.s0))
        return full, halves

    def _weights(self, gradient, tau):
        return np.maximum(FLOOR, 1 / (1 + (gradient / tau) ** 2))

    def _weighted(self, rhs, weights):
        n = 256
        diag = np.bincount(self.i, weights, minlength=n) + np.bincount(self.j, weights, minlength=n)
        gram = np.diag(diag)
        gram[self.i, self.j] = -weights
        gram[self.j, self.i] = -weights
        return cho_solve(cho_factor(self.gram + self.lam * gram), rhs)

    def predict(self, observed, tau, arm="concordant"):
        if tau not in TAUS or arm not in ("baseline", "concordant", "single", "permuted"):
            raise ValueError("Unknown M12 arm or tau")
        y = self._rhs(observed)
        full, halves = self._pilot(y)
        if arm == "baseline" or np.isinf(tau):
            return self._velocity(full)
        gradients = [q[self.j] - q[self.i] for q in halves]
        if arm == "single":
            v, _ = self._velocity(full)
            q = 1000 * (1 / v.ravel() - self.s0)
            strength = np.abs(q[self.j] - q[self.i])
        else:
            a, b = gradients
            strength = np.where(a * b > 0, np.minimum(np.abs(a), np.abs(b)), 0)
        weights = self._weights(strength, tau)
        if arm == "permuted":
            weights = weights[np.random.default_rng(120712).permutation(len(weights))]
        return self._velocity(self._weighted(self.b.T @ y, weights))
