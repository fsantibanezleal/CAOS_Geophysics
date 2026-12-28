"""Bounded exploratory inversion of a strict raw-block EDI preview.

This lane lacks the independent mt-metadata parser and cannot issue an
authenticated M05/M06 receipt. It never accepts a geological truth model.
"""
import numpy as np

from edi_preflight import preview_edi
from electromagnetics import invert_mt, bootstrap_mt, impedance


def _fit(h, f, z, sigma, active, initial, beta, seed):
    return invert_mt(h, f, z, sigma, active=active, initial=initial, beta=beta,
                     methods=("mt-lm",), seed=seed, max_nfev=200)["mt-lm"]


def _summary(run, initial):
    return {
        "initial_ohm_m": list(initial), "model_ohm_m": run["model"],
        "training_objective": run["metrics"]["objective"],
        "training_component_wrms": run["metrics"]["active_component_wrms"],
        "heldout_component_wrms": run["metrics"]["withheld_component_wrms"],
        "solver_success": run["solver"]["success"], "stop_reason": run["solver"]["stop_reason"],
    }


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
    starts = [initial, [30.] * len(initial), [1000.] * len(initial)]
    trials = [_summary(_fit(h, f, z, sigma, active, start, beta, seed), start) for start in starts]
    eligible = [trial for trial in trials if trial["solver_success"]]
    if not eligible:
        raise ValueError("All bounded TRF starts failed")
    selected = min(eligible, key=lambda trial: trial["training_objective"])["initial_ohm_m"]
    run = _fit(h, f, z, sigma, active, selected, beta, seed)
    if not run["solver"]["success"]:
        raise ValueError("The selected bounded TRF solve did not converge")
    baseline = _summary(_fit([], f, z, sigma, active, [100.], beta, seed), [100.])
    alternate_beta = .01 if beta == 0 else (beta * 10 if beta <= .1 else beta / 10)
    beta_fit = _summary(_fit(h, f, z, sigma, active, selected, alternate_beta, seed), selected)
    thickness_fits = [
        {"thickness_m": [v * factor for v in h],
         **_summary(_fit([v * factor for v in h], f, z, sigma, active, selected, beta, seed), selected)}
        for factor in (.8, 1.2) if h
    ]
    uncertainty = bootstrap_mt(run["model"], h, f, sigma, active=active, initial=selected,
                               beta=beta, samples=samples, seed=seed+1)
    # Zyx was not fitted or used to select a start. Preserve its independent
    # component comparison with the sign convention used by the 1D model.
    other = screen["observed"]["yx"]
    other_z = np.asarray(other["real"]) + 1j*np.asarray(other["imag"])
    other_sigma = np.asarray(other["sigma_real_imag_ohm"])
    residual = (impedance(run["model"], h, f) - other_z) / other_sigma
    component_check = {
        "component": "sign-corrected Zyx",
        "training_wrms": float(np.sqrt(np.mean(abs(residual[active])**2)/2)),
        "withheld_wrms": float(np.sqrt(np.mean(abs(residual[~active])**2)/2)),
        "real_residual_sigma": residual.real.tolist(),
        "imag_residual_sigma": residual.imag.tolist(),
        "used_for_selection": False,
    }
    result = {key: run[key] for key in ("model", "predicted", "metrics", "solver",
                                       "identifiability", "state", "objective")}
    result["uncertainty"] = uncertainty
    return {
        "schema": "caos/edi-preliminary-inverse/v1", "screen": screen, "inverse": result,
        "official_parser_verified": False, "truth": None, "parameters": parameters,
        "evaluation_protocol": {
            "component": "xy", "training_mask": active.tolist(),
            "frequency_partition": "every fifth sorted frequency withheld before fitting",
            "selection": "minimum training objective among converged starts; holdout never selects",
            "starts": trials, "selected_start_ohm_m": selected, "halfspace_baseline": baseline,
            "beta_sensitivity": {"beta": alternate_beta, **beta_fit},
            "thickness_sensitivity": thickness_fits,
            "other_component_check": component_check,
            "uncertainty_limit": "Conditional parametric bootstrap at fixed thickness and noise model; not geological truth or posterior coverage.",
            "acceptance": "Exploratory only; official parser and authenticated M05/M06 gates remain required.",
        },
    }
