"""Fixed initial Gauss–Newton preconditioning for the M04 diagnostic only."""
import hashlib
from pathlib import Path
from time import monotonic

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.sparse.linalg import LinearOperator
from simpeg import optimization

import physical_nonlinear_optimizer as native


def workspace_bytes(n, m):
    if type(n) is not int or type(m) is not int or not 1 <= n <= 2048 or not 1 <= m <= 4096:
        raise ValueError('preconditioner_dimensions')
    # Dense Gram, regularizer conversion, face copies, Cholesky and Jacobian temporaries.
    return 8 * (8*n*n + 6*m*n + 64*n)


class InitialGNMetric:
    """One immutable SPD matrix, with a Cholesky factor of the current principal face."""
    def __init__(self, objective, start, limit_bytes):
        n, m = objective.operator.parameters, objective.operator.rows
        self.workspace = workspace_bytes(n, m)
        if type(limit_bytes) is not int or self.workspace > limit_bytes:
            raise ValueError('preconditioner_workspace')
        jac = objective.whitener.whiten(objective.operator.evaluate(start)['jacobian_nT_per_q'])
        matrix = 2 * (jac.T @ jac) + objective.beta * objective.regularizer.hessian.toarray()
        if not np.isfinite(matrix).all() or not np.allclose(matrix, matrix.T, rtol=1e-12, atol=1e-12):
            raise ValueError('preconditioner_symmetry')
        # Remove only floating-point asymmetry from the Gram product.
        matrix = (matrix + matrix.T) * .5
        self.sha256 = hashlib.sha256(matrix.astype('<f8').tobytes()).hexdigest()
        self.matrix = matrix
        self.matrix.flags.writeable = False
        self.indices = self.factor = None
        self.factorizations = self.actions = 0

    def face(self, free):
        n = len(self.matrix)
        if (type(free) is not np.ndarray or free.dtype != np.int64 or free.ndim != 1
                or not len(free) or np.any(free < 0) or np.any(free >= n)
                or np.any(np.diff(free) <= 0)):
            raise ValueError('preconditioner_free_indices')
        if self.indices is None or not np.array_equal(self.indices, free):
            self.factor = cho_factor(self.matrix[np.ix_(free, free)], lower=True, check_finite=True)
            self.indices = free.copy()
            self.factorizations += 1
        indices, factor = self.indices.copy(), self.factor

        def action(v):
            if not native._array(v, n):
                raise ValueError('preconditioner_vector')
            out = np.zeros(n)
            out[indices] = cho_solve(factor, v[indices], check_finite=True)
            self.actions += 1
            return out
        return LinearOperator((n, n), matvec=action, dtype=np.float64)


class _RecordedGN(native._NativeRecorded):
    def __init__(self, objective, identity, lower, upper, budget, metric):
        super().__init__(objective, identity, lower, upper, budget)
        self.metric = metric

    def findSearchDirection(self):
        self.check()
        n = self.identity_value['parameter_count']
        diagonal = self.objective.binding_diagonal(native._owned(self.xc))
        self.check()
        if not native._array(diagonal, n) or np.any(diagonal <= 0.): self.fail('nonfinite')
        if self.diagonal is None: self.diagonal = diagonal.copy()
        elif not np.array_equal(diagonal, self.diagonal): self.fail('state_mismatch')
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            inverse = 1. / self.diagonal
        if not np.isfinite(inverse).all() or np.any(inverse <= 0.): self.fail('nonfinite')
        self.cg_count, self.cg_abs_resid, self.cg_rel_resid = 0, None, None
        if self.release_next:
            self.branch = 0
            direction = self.projection(self.xc - inverse * self.g) - self.xc
        else:
            self.branch = 1
            active = self.activeSet(self.xc)
            free = np.flatnonzero(~active).astype(np.int64)
            supplied = self.metric.face(free)
            self.check()
            def action(v):
                self.check()
                if not native._array(v, n): self.fail('nonfinite')
                result = supplied @ native._owned(v)
                self.check()
                if not native._array(result, n) or np.any(result[active] != 0.): self.fail('state_mismatch')
                return result
            self.approxHinv = LinearOperator((n, n), matvec=action, dtype=np.float64)
            direction = optimization.ProjectedGNCG.findSearchDirection(self)
            if not native._array(direction, n): self.fail('nonfinite')
            if np.any(direction[active] != 0.): self.fail('state_mismatch')
            residual = (~active) * (-self.g - self.H @ direction)
            if not native._array(residual, n): self.fail('nonfinite')
            actual = float(np.linalg.norm(residual))
            self.cg_abs_resid, self.cg_rel_resid = actual, actual / self.initial_residual
            if not native._finite(actual) or not native._finite(self.cg_rel_resid): self.fail('nonfinite')
            if self.cg_count > 512 or actual > 1e-6 * self.initial_residual: self.fail('cg_cap')
        slope = float(np.inner(self.g, direction))
        if not native._array(direction, n) or not native._finite(slope): self.fail('nonfinite')
        if not np.any(direction) or slope >= 0.: self.fail('zero_free_direction')
        return direction


def solve(objective, lower, upper, start, budget, binding):
    """Use the native recorded solver and vendor CG with one fixed initial metric."""
    identity = native._preflight(objective, lower, upper, start, budget, binding)
    opt = _RecordedGN(objective, identity, lower, upper, budget, None)
    metric = None
    try:
        if monotonic() > budget.deadline: opt.fail('wall_cap')
        metric = InitialGNMetric(objective, start, budget.admitted_bytes)
        opt.metric = metric
        opt.check()
        terminal = opt.minimize(opt.evaluate, start.copy())
        if not opt.states or not np.array_equal(terminal, opt.states[-1][0]): opt.fail('state_mismatch')
        replay, _ = opt.evaluate(terminal, True, False)
        opt.components(terminal, replay)
        if replay != opt.states[-1][3]: opt.fail('state_mismatch')
    except native._Failure:
        pass
    except ArithmeticError:
        opt.reason = 'nonfinite'
    except (RuntimeError, ValueError, TypeError, KeyError, np.linalg.LinAlgError):
        opt.reason = 'engine_error'
    finally:
        try: objective.release_state()
        except (RuntimeError, ValueError, TypeError, KeyError, ArithmeticError):
            opt.reason = 'engine_error'
    result = native._result(opt.states, opt.steps, identity['parameter_count'], opt.reason or 'state_mismatch')
    result['preconditioner'] = dict(policy='fixed-initial-gn-principal-face-cholesky-1',
        matrix_sha256=metric.sha256 if metric else None, workspace_estimate_bytes=metric.workspace if metric else None,
        face_factorizations=metric.factorizations if metric else 0, actions=metric.actions if metric else 0)
    return result
