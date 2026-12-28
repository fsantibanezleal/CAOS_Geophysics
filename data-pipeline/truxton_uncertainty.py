"""Conditional sensitivity of station means to hypothetical shared gravity errors."""
import csv
import io
import math

from truxton_gravity_screen import CSV_SHA, FIELDS, pinned, screen


def mean_variance(sigmas, rho):
    """Variance under C=(1-rho)diag(sigma²)+rho sigma sigmaᵀ, 0<=rho<=1."""
    if (not sigmas or not math.isfinite(rho) or not 0 <= rho <= 1
            or any(not math.isfinite(s) or s <= 0 for s in sigmas)):
        raise ValueError("Positive finite deviations and correlation in [0,1] required")
    n = len(sigmas)
    return ((1 - rho) * math.fsum(s*s for s in sigmas)
            + rho * math.fsum(sigmas)**2) / (n*n)


def sensitivity(csv_path, xml_path):
    """Illustrate station-gravity uncertainty only; no CBA covariance is inferred."""
    receipt = screen(csv_path, xml_path)
    raw = pinned(csv_path, 20903, CSV_SHA)
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if tuple(next(reader)) != FIELDS:
        raise ValueError("Unexpected columns")
    sigmas = [float(row[2]) for row in reader if row and row[0]]
    if len(sigmas) != receipt["stations"]:
        raise ValueError("Station count changed")
    return {"schema": "geophysics.truxton-conditional-uncertainty/v1",
            "source_sha256": receipt["csv_sha256"], "metadata_sha256": receipt["metadata_sha256"],
            "stations": len(sigmas), "quantity": "network-adjusted station gravity mean",
            "model": "hypothetical equicorrelation of standardized station-gravity errors",
            "cases": [{"rho": rho, "mean_sigma_mgal": math.sqrt(mean_variance(sigmas, rho))}
                      for rho in (0., .01, .1, .5, 1.)],
            "observed_covariance": None, "cba_sigma": None, "model_eligible": False,
            "limitations": ["Correlation values are scenarios, not measured estimates.",
                            "Correction errors and cross-covariances are not available.",
                            "The mean is an unweighted descriptive statistic, not an inversion."]}
