"""Propagate a single shared magnetic base-reference uncertainty to the mean."""
import math


def shared_base_reference(rows):
    if not rows:
        raise ValueError('No observations for shared-reference propagation')
    reference, shared = rows[0]['base_reference_nt'], rows[0]['base_reference_sigma_nt']
    if any(r['base_reference_nt'] != reference or r['base_reference_sigma_nt'] != shared for r in rows):
        raise ValueError('Shared reference value and standard deviation must be identical across rows')
    n = len(rows)
    mean = math.fsum(r['anomaly_nt'] / n for r in rows)
    independent = math.fsum((r['total_sigma_nt']**2 + r['base_sigma_nt']**2 + r['main_field_sigma_nt']**2) / n**2 for r in rows)
    marginal = math.fsum(r['sigma_nt']**2 / n**2 for r in rows)
    if not all(math.isfinite(v) and v >= 0 for v in (independent, marginal, shared)) or not math.isfinite(mean):
        raise ValueError('Nonfinite covariance propagation')
    return dict(schema='magnetic-shared-base-reference-1', count=n, reference_nt=reference,
                reference_sigma_nt=shared, mean_nt=mean, independent_mean_sigma_nt=math.sqrt(independent),
                shared_mean_sigma_nt=math.sqrt(independent + shared**2),
                incorrectly_independent_mean_sigma_nt=math.sqrt(marginal),
                covariance_definition='C = diag(s_total² + s_base² + s_main²) + s_reference² 11ᵀ; other errors independent')
