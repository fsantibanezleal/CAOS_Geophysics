"""Numerically guarded 2-D multiple-source Werner contact deconvolution.

The solver implements the complex least-squares/polynomial-root formulation
described by Hansen & Simmonds (1993).  It deliberately reports candidate
roots and conditioning; it does not silently filter roots into geological
interpretations or claim PDEPTH parity.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math

import numpy as np
from numpy.typing import NDArray


FloatArray = NDArray[np.float64]
ComplexArray = NDArray[np.complex128]


class WernerError(ValueError):
    """Input or numerical state is outside the supported MSW contract."""


@dataclass(frozen=True)
class WernerRoot:
    """One polynomial root expressed in profile distance and positive-down depth."""

    distance_m: float
    depth_m: float
    residue_real: float
    residue_imag: float


@dataclass(frozen=True)
class WernerFit:
    """Auditable fit diagnostics for one fixed-source-count window."""

    source_count: int
    center_m: float
    scale_m: float
    relative_l2_residual: float
    forward_relative_l2_residual: float | None
    design_condition_number: float
    roots: tuple[WernerRoot, ...]
    accepted: bool
    rejection_reason: str | None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class WernerProfileScan:
    """Per-window candidate roots plus counts for a reproducible profile scan."""

    sample_count_per_window: int
    sample_stride: int
    window_advance: int
    attempted_windows: int
    accepted_windows: int
    rejected_reasons: dict[str, int]
    median_relative_l2_residual: float | None
    maximum_relative_l2_residual: float | None
    median_forward_relative_l2_residual: float | None
    maximum_forward_relative_l2_residual: float | None
    maximum_design_condition_number: float | None
    candidates: tuple[WernerRoot, ...]


@dataclass(frozen=True)
class WernerCluster:
    """Deterministic repeated-window support summary; not a geological pick."""

    candidate_count: int
    distance_m: float
    depth_m: float
    distance_spread_m: float
    depth_spread_m: float
    retained_by_minimum: bool


def cluster_werner_roots(
    roots: tuple[WernerRoot, ...] | list[WernerRoot],
    *,
    radius_fraction: float = 0.15,
    minimum_population: int = 5,
    max_pair_checks: int = 2_000_000,
) -> tuple[WernerCluster, ...]:
    """Group repeated-window roots using a declared depth-scaled graph rule.

    Two roots are adjacent when their Euclidean separation in (distance, depth)
    is no greater than ``radius_fraction * min(depths)``. Connected components
    are returned in stable distance/depth order. This is an explicit
    reconstruction choice for the USGS report's 15%-of-depth, five-solution
    summary, not a claim to reproduce PDEPTH's undocumented clustering code.
    The pair-check cap makes worst-case clustering fail closed on adversarial
    coincident-depth inputs.
    """
    if not math.isfinite(radius_fraction) or not 0.0 < radius_fraction <= 1.0:
        raise WernerError("radius_fraction must be finite and in (0, 1]")
    if not isinstance(minimum_population, int) or isinstance(minimum_population, bool) or minimum_population < 1:
        raise WernerError("minimum_population must be a positive integer")
    if not isinstance(max_pair_checks, int) or isinstance(max_pair_checks, bool) or max_pair_checks < 1:
        raise WernerError("max_pair_checks must be a positive integer")
    if len(roots) > 30_000:
        raise WernerError("candidate count exceeds the 30,000-root clustering limit")
    for root in roots:
        if not all(math.isfinite(value) for value in (root.distance_m, root.depth_m)) or root.depth_m <= 0:
            raise WernerError("clustering requires finite distances and positive depths")
    ordered = sorted(enumerate(roots), key=lambda item: (item[1].depth_m, item[1].distance_m, item[0]))
    parent = list(range(len(roots)))
    rank = [0] * len(roots)

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        a, b = find(left), find(right)
        if a == b:
            return
        if rank[a] < rank[b]:
            a, b = b, a
        parent[b] = a
        if rank[a] == rank[b]:
            rank[a] += 1

    checks = 0
    for position, (left_index, left) in enumerate(ordered):
        maximum_depth = left.depth_m * (1.0 + radius_fraction)
        for right_position in range(position + 1, len(ordered)):
            right_index, right = ordered[right_position]
            if right.depth_m > maximum_depth:
                break
            checks += 1
            if checks > max_pair_checks:
                raise WernerError("cluster pair-check limit exceeded; increase separation or reduce the scan stride")
            radius = radius_fraction * left.depth_m
            if math.hypot(right.distance_m - left.distance_m, right.depth_m - left.depth_m) <= radius:
                union(left_index, right_index)

    groups: dict[int, list[WernerRoot]] = {}
    for index, root in enumerate(roots):
        groups.setdefault(find(index), []).append(root)
    clusters: list[WernerCluster] = []
    for members in groups.values():
        xs = [root.distance_m for root in members]
        zs = [root.depth_m for root in members]
        clusters.append(WernerCluster(
            candidate_count=len(members),
            distance_m=float(sum(xs) / len(xs)),
            depth_m=float(sum(zs) / len(zs)),
            distance_spread_m=float(max(xs) - min(xs)),
            depth_spread_m=float(max(zs) - min(zs)),
            retained_by_minimum=len(members) >= minimum_population,
        ))
    clusters.sort(key=lambda cluster: (cluster.distance_m, cluster.depth_m))
    return tuple(clusters)


def _finite_vector(values: NDArray, name: str, *, complex_values: bool = False) -> NDArray:
    array = np.asarray(values, dtype=np.complex128 if complex_values else np.float64)
    if array.ndim != 1 or not np.all(np.isfinite(array)):
        raise WernerError(f"{name} must be a finite one-dimensional array")
    return array


def fit_analytic_signal_window(
    distance_m: NDArray,
    analytic_signal: NDArray,
    source_count: int,
    *,
    max_condition_number: float = 1.0e10,
    max_relative_residual: float = 0.25,
    min_depth_m: float = 0.0,
) -> WernerFit:
    """Fit the published MSW contact equation to one complex-signal window.

    For ``A(x) = sum(alpha_j / (x - w_j))``, the fitted linear system is

        sum(alpha_k t**k) + sum(b_k t**k A_t) + t**n A_t = 0,

    where ``t=(x-center)/scale`` and ``A_t=scale*A``.  The complex roots of
    ``t**n + sum(b_k*t**k)`` map back to ``w_j=x_j+i*z_j``.  Positive imaginary
    part is depth below the observation plane.  Centering/scaling changes the
    conditioning of the solve without changing the physical roots.

    The equations and analytic-signal formulation follow Hansen & Simmonds
    (1993), DOI 10.1190/1.1443394. This implementation is an independent
    numerical implementation, not source-code or output parity with PDEPTH.
    """
    x = _finite_vector(distance_m, "distance")
    signal = _finite_vector(analytic_signal, "analytic signal", complex_values=True)
    if x.size != signal.size:
        raise WernerError("distance and analytic signal lengths differ")
    if not isinstance(source_count, int) or isinstance(source_count, bool) or source_count < 1 or source_count > 10:
        raise WernerError("source_count must be an integer from 1 through 10")
    if x.size < 2 * source_count + 4:
        raise WernerError("window needs at least 2*source_count+4 samples")
    if np.any(np.diff(x) <= 0):
        raise WernerError("distance must be strictly increasing within a window")
    for value, name in ((max_condition_number, "max_condition_number"),
                        (max_relative_residual, "max_relative_residual"),
                        (min_depth_m, "min_depth_m")):
        if not math.isfinite(value) or value < 0:
            raise WernerError(f"{name} must be finite and nonnegative")

    center = float((x[0] + x[-1]) / 2.0)
    scale = float((x[-1] - x[0]) / 2.0)
    if not math.isfinite(scale) or scale <= 0.0:
        raise WernerError("window coordinate scale must be positive")
    t = (x - center) / scale
    a = signal * scale
    n = source_count

    # Columns are [1,t,...,t^(n-1), A,tA,...,t^(n-1)A]. Solve B*c=-t^n*A.
    powers = np.column_stack([t**k for k in range(n)]).astype(np.complex128)
    design = np.column_stack((powers, powers * a[:, None]))
    target = -(t**n) * a
    coeff, _, rank, singular = np.linalg.lstsq(design, target, rcond=None)
    condition = float(singular[0] / singular[-1]) if singular.size and singular[-1] > 0 else math.inf
    predicted = design @ coeff
    denominator = float(np.linalg.norm(target))
    residual = float(np.linalg.norm(predicted - target) / denominator) if denominator else float(np.linalg.norm(predicted))
    reason: str | None = None
    if rank < 2 * n:
        reason = "rank_deficient_design"
    elif not math.isfinite(condition) or condition > max_condition_number:
        reason = "ill_conditioned_design"
    elif not math.isfinite(residual) or residual > max_relative_residual:
        reason = "large_equation_residual"

    roots: list[WernerRoot] = []
    forward_residual: float | None = None
    if reason is None:
        # np.roots expects descending powers; coeff[n:] are b_0...b_(n-1).
        roots_scaled = np.roots(np.concatenate(([1.0 + 0j], coeff[n:][::-1])))
        # Recover residues from the fitted numerator polynomial. At each root
        # v_j, alpha_j = -P(v_j)/Q'(v_j), with Q(t)=prod(t-v_j).
        alpha_coeff = coeff[:n]
        for root in roots_scaled:
            # Evaluate Q' directly from the fitted denominator coefficients.
            b = coeff[n:]
            derivative = n * root ** (n - 1) + sum(k * b[k] * root ** (k - 1) for k in range(1, n))
            numerator = sum(alpha_coeff[k] * root**k for k in range(n))
            residue = -numerator / derivative if derivative != 0 else complex(math.nan, math.nan)
            distance = center + scale * float(root.real)
            depth = scale * float(root.imag)
            if not all(math.isfinite(v) for v in (distance, depth, residue.real, residue.imag)):
                reason = "nonfinite_polynomial_root"
                roots = []
                break
            roots.append(WernerRoot(distance, depth, float(residue.real), float(residue.imag)))
        if reason is None and any(root.depth_m <= min_depth_m for root in roots):
            reason = "root_not_below_observation_surface"

        if reason is None:
            reconstructed = np.zeros(signal.size, dtype=np.complex128)
            for root in roots:
                residue = complex(root.residue_real, root.residue_imag)
                reconstructed += residue / (x - root.distance_m - 1j * root.depth_m)
            signal_norm = float(np.linalg.norm(signal))
            forward_residual = (
                float(np.linalg.norm(reconstructed - signal) / signal_norm)
                if signal_norm else float(np.linalg.norm(reconstructed))
            )
            if not math.isfinite(forward_residual):
                forward_residual = None

    roots.sort(key=lambda root: (root.distance_m, root.depth_m))
    return WernerFit(n, center, scale, residual, forward_residual, condition, tuple(roots), reason is None, reason)


def synthesize_contact_analytic_signal(
    distance_m: NDArray,
    contacts_m: tuple[tuple[float, float, complex], ...],
) -> ComplexArray:
    """Evaluate the exact 2-D contact analytic-signal model for verification.

    Each tuple is ``(x_m, positive_down_depth_m, complex_residue)`` and the
    field is ``sum(residue/(x - x0 - i*z0))``. This transparent generator is
    intended for controlled numerical validation, not as a geology model.
    """
    x = _finite_vector(distance_m, "distance")
    if np.any(np.diff(x) <= 0):
        raise WernerError("distance must be strictly increasing")
    result = np.zeros(x.size, dtype=np.complex128)
    for x0, depth, residue in contacts_m:
        if not all(math.isfinite(v) for v in (x0, depth, residue.real, residue.imag)) or depth <= 0:
            raise WernerError("synthetic contacts require finite values and positive depth")
        result += residue / (x - x0 - 1j * depth)
    return result


def scan_analytic_signal_profile(
    distance_m: NDArray,
    analytic_signal: NDArray,
    source_count: int,
    *,
    window_samples: int = 22,
    sample_stride: int = 8,
    window_advance: int = 8,
    max_condition_number: float = 1.0e10,
    max_relative_residual: float = 0.25,
) -> WernerProfileScan:
    """Solve overlapping, fixed-count windows of a profile analytic signal.

    ``window_samples`` observations are selected at ``sample_stride`` input
    rows. Starts advance by ``window_advance`` input rows. These are explicit
    caller choices; the defaults echo the 22-observation, 175-row profile
    window described for the USGS Frenchman Flat application, but do not claim
    identical PDEPTH window indexing or clustering behavior.
    """
    x = _finite_vector(distance_m, "distance")
    signal = _finite_vector(analytic_signal, "analytic signal", complex_values=True)
    if x.size != signal.size:
        raise WernerError("distance and analytic signal lengths differ")
    if not isinstance(source_count, int) or isinstance(source_count, bool) or not 1 <= source_count <= 10:
        raise WernerError("source_count must be an integer from 1 through 10")
    if not isinstance(window_samples, int) or isinstance(window_samples, bool):
        raise WernerError("window_samples must be an integer")
    if not isinstance(sample_stride, int) or isinstance(sample_stride, bool) or sample_stride < 1:
        raise WernerError("sample_stride must be a positive integer")
    if not isinstance(window_advance, int) or isinstance(window_advance, bool) or window_advance < 1:
        raise WernerError("window_advance must be a positive integer")
    if window_samples < 1:
        raise WernerError("window_samples must be positive")
    if window_samples < 2 * source_count + 4:
        raise WernerError("window_samples must be at least 2*source_count+4")
    if np.any(np.diff(x) <= 0):
        raise WernerError("profile distance must be strictly increasing")
    last_offset = (window_samples - 1) * sample_stride
    if x.size <= last_offset:
        raise WernerError("profile is shorter than one selected window")

    candidates: list[WernerRoot] = []
    rejected: dict[str, int] = {}
    residuals: list[float] = []
    forward_residuals: list[float] = []
    conditions: list[float] = []
    attempts = accepted = 0
    for start in range(0, x.size - last_offset, window_advance):
        indices = start + np.arange(window_samples) * sample_stride
        fit = fit_analytic_signal_window(
            x[indices], signal[indices], source_count,
            max_condition_number=max_condition_number,
            max_relative_residual=max_relative_residual,
        )
        attempts += 1
        if fit.accepted:
            accepted += 1
            residuals.append(fit.relative_l2_residual)
            if fit.forward_relative_l2_residual is not None:
                forward_residuals.append(fit.forward_relative_l2_residual)
            conditions.append(fit.design_condition_number)
            candidates.extend(fit.roots)
        else:
            reason = fit.rejection_reason or "unspecified_rejection"
            rejected[reason] = rejected.get(reason, 0) + 1
    return WernerProfileScan(
        window_samples, sample_stride, window_advance, attempts, accepted, rejected,
        float(np.median(residuals)) if residuals else None,
        max(residuals) if residuals else None,
        float(np.median(forward_residuals)) if forward_residuals else None,
        max(forward_residuals) if forward_residuals else None,
        max(conditions) if conditions else None,
        tuple(candidates),
    )
