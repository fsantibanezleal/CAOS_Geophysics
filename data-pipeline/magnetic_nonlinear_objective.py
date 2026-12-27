"""Local exact-total magnetic objective and Gauss–Newton derivatives.

This evaluator is separate from the certified affine optimizer binding.
"""
import numpy as np
import hashlib
import re
from scipy.sparse.linalg import LinearOperator

from magnetic_inverse import MagneticQuantity
from magnetic_likelihood import GaussianWhitener
from magnetic_optimizer_adapter import MagneticRegularizer


class ExactTotalObjective:
    def __init__(self, operator, regularizer, observed, noise, beta,
                 source_inventory_sha256, allocation_plan_sha256):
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
        for digest in (source_inventory_sha256, allocation_plan_sha256):
            if type(digest) is not str or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("source and allocation SHA256 required")
        self.operator, self.regularizer, self.beta = operator, regularizer, beta
        self.observed = observed.copy()
        self.observed.flags.writeable = False
        self.source, self.allocation = source_inventory_sha256, allocation_plan_sha256
        self._diagonal = None
        noise_bytes = np.asarray(noise["values"]).tobytes(order="C")
        payload = (operator.operand_sha256.encode() + regularizer.sha256.encode()
                   + source_inventory_sha256.encode() + allocation_plan_sha256.encode()
                   + self.observed.astype("<f8").tobytes() + noise_bytes
                   + repr((beta, noise["kind"])).encode())
        self.sha256 = hashlib.sha256(payload).hexdigest()
        self.whitener = GaussianWhitener(noise["kind"], np.array(noise["values"], copy=True),
                                        np.arange(operator.rows, dtype=np.int64))

    def evaluate(self, q, return_g=False, return_H=False):
        if type(return_g) is not bool or type(return_H) is not bool:
            raise TypeError("derivative flags must be bool")
        state = self.operator.evaluate(q)
        residual = self.whitener.whiten(state["prediction_nT"] - self.observed)
        jac = self.whitener.whiten(state["jacobian_nT_per_q"])
        reg = self.regularizer.evaluate(q)
        phi = float(residual @ residual) + self.beta * float(reg["phi"])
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
        residual = self.whitener.whiten(prediction - self.observed)
        phi_d = float(residual @ residual)
        phi_m = float(self.regularizer.evaluate(q)["phi"])
        weighted = self.beta * phi_m
        return {"phi_d": phi_d, "phi_m": weighted, "phi_engine": phi_d + weighted,
                "engine_terms": (phi_d, 0., weighted, 0., 0.)}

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
        # The native solver requires a fixed preconditioner throughout a solve.
        if self._diagonal is not None:
            return self._diagonal.copy()
        jac = self.whitener.whiten(self.operator.evaluate(q)["jacobian_nT_per_q"])
        diagonal = 2 * np.sum(jac * jac, axis=0) + self.beta * self.regularizer.hessian_diagonal
        if not np.isfinite(diagonal).all() or np.any(diagonal <= 0):
            raise ValueError("positive Gauss-Newton preconditioner required")
        self._diagonal = diagonal.copy()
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

    def identity(self):
        import physical_nonlinear_optimizer as solver
        return dict(mode="nonlinear_gauss_newton", runtime_epoch=solver.RUNTIME_EPOCH,
            objective_sha256=self.sha256, source_inventory_sha256=self.source,
            q_unit="q=chi_si/0.01", physical_unit="si", physical_scale=(.01,),
            parameter_count=self.operator.parameters, observation_rows=self.operator.rows,
            observation_components=1, beta_engine=1., stage_index=0,
            allocation_plan_sha256=self.allocation)

    def release_state(self):
        """No persistent optimizer state is retained by this evaluator."""
        self._diagonal = None


def solve_exact_total(objective, lower, upper, start, *, deadline, steps,
                      resource_limit_bytes, admitted_bytes):
    """Run the native nonlinear solver under the caller's original bounded budget."""
    import physical_nonlinear_optimizer as solver
    if type(objective) is not ExactTotalObjective:
        raise TypeError("owned exact-total objective required")
    binding = solver.NonlinearBinding(
        "physical_nonlinear_optimizer.solve_bounded_nonlinear",
        solver.SOURCE_SHA256, solver.VENDOR_SOURCE_SHA256, objective.source,
        solver.RUNTIME_EPOCH, solver.POLICY)
    budget = solver.NonlinearBudget(deadline, steps, resource_limit_bytes,
                                    admitted_bytes, objective.allocation)
    return solver.solve_bounded_nonlinear(objective, lower, upper, start,
                                         budget=budget, binding=binding)
