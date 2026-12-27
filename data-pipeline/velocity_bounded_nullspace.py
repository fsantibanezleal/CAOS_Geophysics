"""Box-feasible ray-nullspace correction for M12.

Alternating Dykstra projections solve the Euclidean projection onto the
intersection of the slowness box and the affine straight-ray data constraint.
The baseline is feasible, so the intersection is nonempty. Failure to meet the
declared residual tolerance is an error, never a silently clipped prediction.
"""
import numpy as np

from velocity_nullspace_refinement_v11 import nullspace_basis

LOWER = 1.0 / 4000.0
UPPER = 1.0 / 1400.0
TOL = 1e-12  # slowness [s/m]
MAX_ITER = 2000


def project(base, proposed, matrix, basis=None, *, tolerance=TOL, max_iter=MAX_ITER):
    """Return nearest feasible slowness and convergence diagnostics."""
    base, proposed, matrix = (np.asarray(x, dtype=np.float64) for x in (base, proposed, matrix))
    if (base.ndim not in (1, 2) or proposed.shape != base.shape or matrix.ndim != 2
        or matrix.shape[1] != base.shape[-1] or not all(np.isfinite(x).all() for x in (base, proposed, matrix))
        or np.any(base < LOWER - tolerance) or np.any(base > UPPER + tolerance)
        or tolerance <= 0 or max_iter < 1):
        raise ValueError("invalid feasible-projection inputs")
    if basis is None:
        basis, _ = nullspace_basis(matrix)
    basis = np.asarray(basis, dtype=np.float64)
    if (basis.ndim != 2 or basis.shape[0] != base.shape[-1] or not np.isfinite(basis).all()
        or not np.allclose(basis.T @ basis, np.eye(basis.shape[1]), atol=1e-10, rtol=0)
        or np.max(np.abs(matrix @ basis), initial=0.) > 1e-8):
        raise ValueError("invalid orthonormal nullspace basis")
    # Work in perturbations around the feasible baseline to avoid cancellation.
    x = proposed - base
    p, q = np.zeros_like(x), np.zeros_like(x)
    lower, upper = LOWER - base, UPPER - base
    for iteration in range(1, max_iter + 1):
        old = x.copy()
        y = x + p
        z = (y @ basis) @ basis.T
        p = y - z
        y = z + q
        x = np.clip(y, lower, upper)
        q = y - x
        # Both iterate change and distance to the affine subspace are required.
        residual = np.max(np.abs(x - (x @ basis) @ basis.T), initial=0.)
        if np.max(np.abs(x - old), initial=0.) <= tolerance and residual <= tolerance:
            return base + x, {"iterations": iteration, "subspace_error_s_per_m": float(residual),
                              "ray_change_s": float(np.max(np.abs(x @ matrix.T), initial=0.))}
    raise ArithmeticError("box/nullspace projection did not converge")


def refine(cohort, baseline, prediction, ops, alpha, bases):
    """Apply the bounded correction without consulting velocity truth values."""
    if not np.isfinite(alpha) or not 0 <= alpha <= 2:
        raise ValueError("invalid correction scale")
    base, learned = np.asarray(baseline, dtype=float), np.asarray(prediction, dtype=float)
    labels = np.asarray(cohort["acquisition"])
    if (base.shape != learned.shape or base.ndim != 3 or len(labels) != len(base)
        or not np.isfinite(learned).all() or np.any(learned <= 0)):
        raise ValueError("invalid velocity arrays")
    output = np.empty_like(base)
    diagnostics = {}
    for label in np.unique(labels):
        ids = np.flatnonzero(labels == label)
        a = ops[label]["cell"]
        b = (1 / base[ids]).reshape(len(ids), -1)
        p = b + alpha * ((1 / learned[ids]).reshape(len(ids), -1) - b)
        result, receipt = project(b, p, a, bases[label][0])
        output[ids] = (1 / result).reshape(base[ids].shape)
        diagnostics[str(label)] = receipt
    return output, diagnostics
