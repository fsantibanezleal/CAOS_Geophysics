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
