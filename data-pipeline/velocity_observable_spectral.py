"""Prior-whitened observable-mode shrinkage for a bounded M12 experiment."""
import numpy as np
from scipy.linalg import eigh, svd


class ObservableSpectral:
    """Geometry-only factorization. Inference receives picks, never truth."""

    def __init__(self, inverse, prior_gram):
        self.inv = inverse
        eigenvalues, basis = eigh(prior_gram)
        if np.any(eigenvalues <= 0):
            raise ValueError("Prior precision must be positive definite")
        self.root = (basis * np.sqrt(eigenvalues)) @ basis.T
        self.inverse_root = (basis / np.sqrt(eigenvalues)) @ basis.T
        u, d, vt = svd(inverse.b @ self.inverse_root, full_matrices=False)
        tol = max(inverse.b.shape) * np.finfo(float).eps * d[0]
        keep = d > tol
        if not np.any(keep):
            raise ValueError("Operator has no observable modes")
        self.u, self.d, self.v = u[:, keep], d[keep], vt[keep].T
        self.tolerance = float(tol)
        self.threshold = 0.1 * np.sqrt(2 * np.log(len(self.d)))

    def coefficients(self, picks, threshold=None):
        t = self.threshold if threshold is None else threshold
        if not np.isfinite(t) or t < 0:
            raise ValueError("Invalid noise threshold")
        e = self.u.T @ self.inv._rhs(picks)
        shrunk = np.sign(e) * np.maximum(np.abs(e) - t, 0)
        return self.d / (1 + self.d**2) * shrunk, int(np.count_nonzero(shrunk))

    def predict(self, picks):
        coeff, count = self.coefficients(picks)
        q = self.inverse_root @ (self.v @ coeff)
        velocity, clipped = self.inv._velocity(q)
        return velocity, clipped, count

    def error_components(self, truth, picks, threshold=None):
        """Scoring only, in prior-whitened coordinates before bounds clipping."""
        coeff, _ = self.coefficients(picks, threshold)
        true_z = self.root @ (1000 * (1 / np.asarray(truth).ravel() - self.inv.s0))
        true_row = self.v.T @ true_z
        null = true_z - self.v @ true_row
        return {"row_squared": float(np.sum((coeff - true_row)**2)),
                "null_squared": float(null @ null)}
