"""Bounded exploratory inversion of a strict raw-block EDI preview.

This lane lacks the independent mt-metadata parser and cannot issue an
authenticated M05/M06 receipt. It never accepts a geological truth model.
"""
import numpy as np

from edi import preview_edi
from electromagnetics import invert_mt, bootstrap_mt


def preview_inverse(path, options, parameters):
    if set(parameters) != {"thickness_m", "initial_ohm_m", "beta", "bootstrap_samples", "seed"}:
        raise ValueError("Unexpected exploratory inverse parameters")
    h, initial = parameters["thickness_m"], parameters["initial_ohm_m"]
    beta, samples, seed = (parameters[k] for k in ("beta", "bootstrap_samples", "seed"))
    if (not isinstance(h, list) or not isinstance(initial, list) or len(h) > 1
            or len(initial) != len(h)+1
            or any(type(v) not in (int, float) or not np.isfinite(v) or not 2 <= v <= 4000 for v in h)
            or any(type(v) not in (int, float) or not np.isfinite(v) or not 1 < v < 6000 for v in initial)
            or type(beta) not in (int, float) or not np.isfinite(beta) or not 0 <= beta <= 1
            or type(samples) is not int or not 20 <= samples <= 40
            or type(seed) is not int or not 0 <= seed <= 2147483647):
        raise ValueError("Require bounded fixed layers, resistivity, beta, bootstrap count and seed")
    screen = preview_edi(path, **options)
    if not screen["compatibility"]["passes_screen"]:
        raise ValueError("The tensor fails the necessary isotropic 1D screen")
    f = np.asarray(screen["frequencies_hz"])
    if not 12 <= len(f) <= 64:
        raise ValueError("Browser inverse requires 12 to 64 frequencies")
    observed = screen["observed"]["xy"]
    z = np.asarray(observed["real"]) + 1j*np.asarray(observed["imag"])
    sigma = np.asarray(observed["sigma_real_imag_ohm"])
    active = np.arange(len(f)) % 5 != 4
    run = invert_mt(h, f, z, sigma, active=active, initial=initial, beta=beta,
                    methods=("mt-lm",), seed=seed, max_nfev=200)["mt-lm"]
    if not run["solver"]["success"]:
        raise ValueError("The bounded TRF solve did not converge")
    uncertainty = bootstrap_mt(run["model"], h, f, sigma, active=active, initial=initial,
                               beta=beta, samples=samples, seed=seed+1)
    result = {key: run[key] for key in ("model", "predicted", "metrics", "solver",
                                       "identifiability", "state", "objective")}
    result["uncertainty"] = uncertainty
    return {
        "schema": "caos/edi-preliminary-inverse/v1", "screen": screen, "inverse": result,
        "official_parser_verified": False, "truth": None, "parameters": parameters,
        "evaluation_protocol": {
            "component": "xy", "training_mask": active.tolist(),
            "frequency_partition": "every fifth sorted frequency withheld before fitting",
            "uncertainty_limit": "Conditional parametric bootstrap at fixed thickness and noise model; not geological truth or posterior coverage.",
            "acceptance": "Exploratory only; official parser and authenticated M05/M06 gates remain required.",
        },
    }
