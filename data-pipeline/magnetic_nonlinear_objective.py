"""Local exact-total magnetic objective and Gauss–Newton derivatives.

This evaluator is separate from the certified affine optimizer binding.
"""
import numpy as np
from scipy.sparse.linalg import LinearOperator

from magnetic_inverse import MagneticQuantity
from magnetic_likelihood import GaussianWhitener
from magnetic_optimizer_adapter import MagneticRegularizer


class ExactTotalObjective:
    def __init__(self, operator, regularizer, observed, noise, beta):
        if type(operator) is not MagneticQuantity or operator.quantity != "exact_total_anomaly_nT":
            raise TypeError("exact-total operator required")
        if type(regularizer) is not MagneticRegularizer or regularizer.parameter_count != operator.parameters:
            raise ValueError("matching magnetic regularizer required")
        if type(observed) is not np.ndarray or observed.dtype != np.float64 or observed.shape != (operator.rows,):
            raise ValueError("native scalar observation vector required")
        if not np.isfinite(observed).all() or type(beta) is not float or not np.isfinite(beta) or beta <= 0:
            raise ValueError("finite observations and positive beta required")
        if type(noise) is not dict or set(noise) != {"kind", "values"}:
            raise ValueError("closed noise contract required")
        self.operator, self.regularizer, self.beta = operator, regularizer, beta
        self.observed = observed.copy()
        self.whitener = GaussianWhitener(noise["kind"], np.array(noise["values"], copy=True),
                                        np.arange(operator.rows, dtype=np.int64))

    def evaluate(self, q, return_g=False, return_H=False):
        if type(return_g) is not bool or type(return_H) is not bool:
            raise TypeError("derivative flags must be bool")
        state = self.operator.evaluate(q)
        residual = self.whitener.whiten(state["prediction_nT"] - self.observed)
        jac = self.whitener.whiten(state["jacobian_nT_per_q"])
        reg = self.regularizer.evaluate(q)
        phi = float(residual @ residual + self.beta * reg["phi"])
        if not np.isfinite(phi) or not np.isfinite(jac).all():
            raise FloatingPointError("nonfinite exact-total objective")
        result = [phi]
        if return_g:
            gradient = 2 * jac.T @ residual + self.beta * reg["gradient_q"]
            if not np.isfinite(gradient).all():
                raise FloatingPointError("nonfinite exact-total gradient")
            result.append(gradient)
        if return_H:
            hessian = self.regularizer.hessian
            result.append(LinearOperator((len(q), len(q)), dtype=np.float64,
                matvec=lambda v: 2 * jac.T @ (jac @ v) + self.beta * (hessian @ v)))
        return tuple(result) if return_g or return_H else phi

    def components(self, q):
        prediction = self.operator.evaluate(q)["prediction_nT"]
        phi_d = self.whitener.squared_norm(prediction - self.observed)
        phi_m = float(self.regularizer.evaluate(q)["phi"])
        return {"phi_d": phi_d, "phi_m": phi_m, "phi_engine": phi_d + self.beta * phi_m}

    def exact_hessian(self, q):
        # H_data = 2 J' P J + 2 sum_i (P r)_i Hessian(H_i).
        state = self.operator.evaluate(q)
        jac = self.whitener.whiten(state["jacobian_nT_per_q"])
        precision_residual = self.whitener.precision(state["prediction_nT"] - self.observed)
        scaled, background, _, _, _ = self.operator.operand_snapshot()
        kernel = scaled.reshape(self.operator.rows, 3, self.operator.parameters)
        total = np.einsum("nca,a->nc", kernel, q) + background
        amplitude = np.linalg.norm(total, axis=1)
        unit = total / amplitude[:, None]
        reg = self.regularizer.hessian
        def action(v):
            kv = np.einsum("nca,a->nc", kernel, v)
            transverse = kv - unit * np.einsum("nc,nc->n", unit, kv)[:, None]
            curvature = np.einsum("nca,nc->a", kernel,
                transverse * (precision_residual / amplitude)[:, None])
            return 2 * jac.T @ (jac @ v) + 2 * curvature + self.beta * (reg @ v)
        return LinearOperator((len(q), len(q)), dtype=np.float64, matvec=action)

    def binding_diagonal(self, q):
        jac = self.whitener.whiten(self.operator.evaluate(q)["jacobian_nT_per_q"])
        diagonal = 2 * np.sum(jac * jac, axis=0) + self.beta * self.regularizer.hessian_diagonal
        if not np.isfinite(diagonal).all() or np.any(diagonal <= 0):
            raise ValueError("positive Gauss-Newton preconditioner required")
        return diagonal

    def free_metric(self, q, free_indices):
        n = self.operator.parameters
        if (type(free_indices) is not np.ndarray or free_indices.dtype != np.int64
            or free_indices.ndim != 1 or np.any(free_indices < 0)
            or np.any(free_indices >= n) or np.any(np.diff(free_indices) <= 0)):
            raise ValueError("ordered free indices required")
        indices = free_indices.copy()
        inverse = 1 / self.binding_diagonal(q)
        def action(v):
            out = np.zeros(n)
            out[indices] = inverse[indices] * v[indices]
            return out
        return LinearOperator((n, n), dtype=np.float64, matvec=action)
