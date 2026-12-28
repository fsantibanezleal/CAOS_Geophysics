"""Generate small independent SciPy constrained-QP controls for browser projection."""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, minimize
from scipy.linalg import qr


def controls():
    rng = np.random.default_rng(20261230)
    cases = []
    for index in range(8):
        n, m = 8, 3
        matrix = rng.uniform(0.1, 3, (m, n))
        if index % 2:
            matrix = np.vstack([matrix, 2 * matrix[0]])
        base = rng.uniform(1400, 4000, n)
        if index % 3 == 0:
            base[:2] = [1400, 4000]
        learned = rng.uniform(1400, 4000, n)
        b, proposed = 1 / base, 1 / learned
        # Work in scaled perturbations to avoid numerical stopping at zero.
        target = 1000 * (proposed - b)
        _, r, piv = qr(matrix.T, pivoting=True, mode="economic")
        rank = np.linalg.matrix_rank(r)
        independent = matrix[piv[:rank]]
        result = minimize(lambda x: .5 * np.sum((x-target)**2), np.zeros(n),
                          jac=lambda x: x-target, method="SLSQP",
                          constraints=[LinearConstraint(independent, 0, 0)],
                          bounds=Bounds(1000*(1/4000-b), 1000*(1/1400-b)),
                          options={"ftol": 1e-14, "maxiter": 1000})
        if not result.success or np.max(np.abs(matrix @ result.x)) > 1e-9:
            raise ArithmeticError(result.message)
        cases.append(dict(base=base.tolist(), learned=learned.tolist(), matrix=matrix.tolist(),
                          slowness=(b+result.x/1000).tolist()))
    return cases


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "frontend/src/test/velocity-projection-oracle.json"
    target.write_text(json.dumps(controls(), indent=2, allow_nan=False) + "\n", encoding="utf-8")
