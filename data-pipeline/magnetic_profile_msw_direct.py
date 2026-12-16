"""Independent physical-pole baseline for multiple-contact analytic signals.

Unlike the MSW coefficient-polynomial solver, this offline validation engine
optimizes physical pole coordinates directly and eliminates complex residues
by variable projection. It is a numerical cross-check, not a claim of superior
field accuracy or a browser dependency.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import least_squares


class DirectFitError(ValueError):
    """Input or numerical state is outside the independent-fit contract."""


@dataclass(frozen=True)
class DirectContactFit:
    """Best bounded physical-pole fit with all deterministic start receipts."""

    source_count: int
    center_m: float
    scale_m: float
    roots: tuple[dict[str, float], ...]
    forward_relative_l2_residual: float
    linear_design_condition_number: float
    converged: bool
    best_cost: float
    starts: tuple[dict[str, float | int | bool], ...]

    def to_dict(self) -> dict:
        return asdict(self)


def fit_contacts_variable_projection(
    distance_m: NDArray,
    analytic_signal: NDArray,
    source_count: int,
    *,
    seed: int = 20261213,
    starts: int = 12,
    max_nfev: int = 600,
) -> DirectContactFit:
    r"""Fit the complex contact model by bounded nonlinear variable projection.

    For fixed poles \(u_j+i v_j\), the complex residues are obtained from a
    linear least-squares solve. SciPy's real trust-region solver then optimizes
    only the 2*n physical pole coordinates against concatenated real/imaginary
    residuals. Inputs are centered/scaled; horizontal poles are bounded to the
    profile plus half-span and depth is constrained to (0, 5 half-spans].
    Every seeded start is reported so local minima cannot be hidden.
    """
    x = np.asarray(distance_m, dtype=np.float64)
    signal = np.asarray(analytic_signal, dtype=np.complex128)
    if not isinstance(source_count, int) or isinstance(source_count, bool) or not 1 <= source_count <= 3:
        raise DirectFitError("source_count must be an integer from 1 through 3")
    if x.ndim != 1 or signal.ndim != 1 or x.size != signal.size:
        raise DirectFitError("distance and analytic signal must be equal-length vectors")
    if x.size < 2 * source_count + 4 or not np.all(np.isfinite(x)) or not np.all(np.isfinite(signal)):
        raise DirectFitError("vectors must be finite and long enough for the selected source count")
    if np.any(np.diff(x) <= 0):
        raise DirectFitError("distance must be strictly increasing")
    if not isinstance(starts, int) or isinstance(starts, bool) or not 1 <= starts <= 32:
        raise DirectFitError("starts must be an integer from 1 through 32")
    if not isinstance(max_nfev, int) or isinstance(max_nfev, bool) or not 1 <= max_nfev <= 2_000:
        raise DirectFitError("max_nfev must be an integer from 1 through 2000")

    center = float((x[0] + x[-1]) / 2.0)
    scale = float((x[-1] - x[0]) / 2.0)
    if not math.isfinite(scale) or scale <= 0:
        raise DirectFitError("profile coordinate scale must be positive")
    t = (x - center) / scale
    y = signal * scale
    count = source_count
    lower = np.tile(np.asarray((-1.5, 1e-4)), count)
    upper = np.tile(np.asarray((1.5, 5.0)), count)
    rng = np.random.default_rng(seed)

    def project(parameters: NDArray) -> tuple[NDArray, NDArray, float]:
        poles = parameters[0::2] + 1j * parameters[1::2]
        design = 1.0 / (t[:, None] - poles[None, :])
        residues, _, rank, singular = np.linalg.lstsq(design, y, rcond=None)
        condition = float(singular[0] / singular[-1]) if singular.size and singular[-1] > 0 else math.inf
        prediction = design @ residues
        if rank < count or not math.isfinite(condition):
            return residues, prediction, condition
        return residues, prediction, condition

    def residual(parameters: NDArray) -> NDArray:
        _, prediction, _ = project(parameters)
        difference = prediction - y
        return np.concatenate((difference.real, difference.imag))

    start_receipts: list[dict[str, float | int | bool]] = []
    best = None
    best_fit = None
    for start_index in range(starts):
        initial = np.empty(2 * count, dtype=np.float64)
        initial[0::2] = rng.uniform(-1.0, 1.0, count)
        initial[1::2] = np.exp(rng.uniform(math.log(0.03), math.log(2.5), count))
        result = least_squares(
            residual, initial, bounds=(lower, upper), method="trf", x_scale="jac",
            ftol=1e-11, xtol=1e-11, gtol=1e-11, max_nfev=max_nfev,
        )
        residues, prediction, condition = project(result.x)
        relative = float(np.linalg.norm(prediction - y) / np.linalg.norm(y)) if np.linalg.norm(y) else float(np.linalg.norm(prediction))
        cost = float(np.dot(result.fun, result.fun) / 2.0)
        start_receipts.append({
            "start_index": start_index,
            "converged": bool(result.success),
            "status": int(result.status),
            "nfev": int(result.nfev),
            "cost": cost,
            "forward_relative_l2_residual": relative,
            "optimality": float(result.optimality),
        })
        if best is None or cost < best:
            best, best_fit = cost, (result, residues, prediction, condition, relative)

    if best_fit is None or best is None:
        raise DirectFitError("no optimization start produced a result")
    result, residues, prediction, condition, relative = best_fit
    roots = []
    for pole, residue in zip(result.x[0::2] + 1j * result.x[1::2], residues, strict=True):
        roots.append({
            "distance_m": center + scale * float(pole.real),
            "depth_positive_down_m": scale * float(pole.imag),
            "residue_real": float(residue.real),
            "residue_imag": float(residue.imag),
        })
    roots.sort(key=lambda root: (root["distance_m"], root["depth_positive_down_m"]))
    return DirectContactFit(
        count, center, scale, tuple(roots), relative, condition, bool(result.success),
        best, tuple(start_receipts),
    )
