"""Local fixed-objective magnetic resolution diagnostics.

The caller supplies the whitened physical Jacobian, half the penalty Hessian,
and the certified free face. This is a linearized resolution operator, not a
posterior covariance. Bound-locked output parameters have zero response.
"""
import numpy as np
from scipy.linalg import cho_factor, cho_solve, cholesky, svdvals
from scipy.sparse import issparse

MAX_PARAMETERS = 2048
MAX_ENTRIES = 12_582_912


def sensitivity_norms(jacobian_q, whitener, chi_scale):
    """Return physical and whitened L2 column norms at a fixed model.

    The caller selects the final development rows and their principal noise
    covariance. The solver differentiates with respect to q = chi / chi_scale.
    """
    j = jacobian_q
    if (type(j) is not np.ndarray or j.dtype != np.float64 or j.ndim != 2
            or not 1 <= j.shape[1] <= MAX_PARAMETERS or not 1 <= j.size <= MAX_ENTRIES
            or not np.isfinite(j).all() or type(chi_scale) is not float
            or not np.isfinite(chi_scale) or chi_scale <= 0):
        raise ValueError("sensitivity: bounded finite Jacobian and positive physical scale required")
    physical = j / chi_scale
    weighted = whitener.whiten(physical)
    result = (np.linalg.norm(physical, axis=0), np.linalg.norm(weighted, axis=0))
    if not all(np.isfinite(value).all() for value in result):
        raise FloatingPointError("sensitivity: nonfinite column norm")
    return result


def resolution(jacobian_w, penalty_quadratic, beta, free_indices):
    """Compute at most eight point-spread columns, dense output only for A<=64.

    penalty_quadratic is R.T @ R, i.e. half the penalty Hessian for
    phi=||W r||^2+beta*||R(q-qref)||^2. Indices refer to the original
    active-column order. For nonlinear data this is a local Gauss-Newton
    approximation at the supplied model. Frozen sparse weights must be
    supplied explicitly by the caller if used.
    """
    j = jacobian_w
    if (type(j) is not np.ndarray or j.dtype != np.float64 or j.ndim != 2
            or not 1 <= j.shape[1] <= MAX_PARAMETERS or not 1 <= j.shape[0]
            or j.size > MAX_ENTRIES or not np.isfinite(j).all()):
        raise ValueError("jacobian_w: bounded finite float64 matrix required")
    a = j.shape[1]
    if type(beta) not in (float, int) or not np.isfinite(beta) or beta <= 0:
        raise ValueError("beta: positive finite value required")
    free = free_indices
    if (type(free) is not np.ndarray or free.dtype != np.int64 or free.ndim != 1
            or len(free) > a or np.any(free < 0) or np.any(free >= a) or np.any(np.diff(free) <= 0)):
        raise ValueError("free_indices: increasing original active indices required")
    r = penalty_quadratic
    if issparse(r):
        if r.shape != (a, a) or r.dtype != np.float64 or not np.isfinite(r.data).all():
            raise ValueError("penalty: finite float64 square matrix required")
        r = r.tocsr()
        block = r[free][:, free].toarray()
    else:
        if (type(r) is not np.ndarray or r.dtype != np.float64 or r.shape != (a, a)
                or not np.isfinite(r).all()):
            raise ValueError("penalty: finite float64 square matrix required")
        block = r[np.ix_(free, free)]
    if not np.allclose(block, block.T, rtol=1e-12, atol=1e-14):
        raise ValueError("penalty: symmetric free block required")
    selected = (np.arange(a, dtype=np.int64) if a <= 8 else
                np.array([i * (a - 1) // 7 for i in range(8)], dtype=np.int64))
    point = np.zeros((a, len(selected)), dtype=np.float64)
    matrix = np.zeros((a, a), dtype=np.float64) if a <= 64 else None
    singular = np.empty(0, dtype=np.float64)
    if len(free):
        jf = j[:, free]
        gram = jf.T @ jf
        h = gram + float(beta) * block
        try:
            factor = cho_factor(h, lower=True, check_finite=True)
        except (ValueError, np.linalg.LinAlgError) as exc:
            raise ValueError("resolution: positive-definite free Hessian required") from exc
        # Perturbing any true cell changes data. Only output rows are fixed.
        point[free] = cho_solve(factor, jf.T @ j[:, selected])
        if matrix is not None:
            matrix[free] = cho_solve(factor, jf.T @ j)
            # Use the identical solved columns in both exported representations.
            point = matrix[:, selected].copy()
            # Singular values of the stacked whitened data and regularization
            # operator, as specified by the portable result contract.
            try:
                root = cholesky(block, lower=False)
            except np.linalg.LinAlgError as exc:
                raise ValueError("resolution: positive-definite penalty required") from exc
            values = svdvals(np.vstack((jf, np.sqrt(float(beta)) * root)))
            singular = np.pad(values, (0, len(free) - len(values)))
    if not np.isfinite(point).all() or (matrix is not None and not np.isfinite(matrix).all()):
        raise FloatingPointError("resolution: nonfinite result")
    return {"free_indices": free.copy(), "selected_indices": selected, "point_spread": point,
            "matrix": matrix, "diagonal": None if matrix is None else np.diag(matrix).copy(),
            "singular_values": singular if a <= 64 and len(free) else None}
