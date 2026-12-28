"""Development-only covariance and temporal-background sensitivity for Sierra Vista."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np
import pyproj

import sierra_vista_m02_repeat_scatter as repeat

MAX_ROWS = 128
# Hypotheses, not parameters estimated from the USGS network.
SCENARIOS = (
    ("independent", 0.0, 5000.0, 0.0),
    ("spatial_5km", 0.5, 5000.0, 0.0),
    ("spatial_5km_shared_epoch", 0.5, 5000.0, 0.5),
    ("spatial_20km", 0.8, 20000.0, 0.0),
)


def covariance(xy, sd14, sd15, rho, length, gamma):
    """Covariance of epoch differences in microGal squared under a separable model."""
    xy, sd14, sd15 = (np.asarray(a, dtype=float) for a in (xy, sd14, sd15))
    n = len(sd14)
    if (not 2 <= n <= MAX_ROWS or xy.shape != (n, 2) or sd15.shape != (n,)
            or sd14.shape != (n,) or not all(np.isfinite(a).all() for a in (xy, sd14, sd15))
            or min(sd14.min(), sd15.min()) <= 0 or not 0 <= rho < 1
            or not length > 0 or not -1 < gamma < 1):
        raise ValueError("Invalid covariance inputs")
    distance = np.linalg.norm(xy[:, None, :] - xy[None, :, :], axis=2)
    correlation = (1 - rho) * np.eye(n) + rho * np.exp(-distance / length)
    c14 = sd14[:, None] * correlation * sd14[None, :]
    c15 = sd15[:, None] * correlation * sd15[None, :]
    cross = gamma * sd14[:, None] * correlation * sd15[None, :]
    result = c14 + c15 - cross - cross.T
    np.linalg.cholesky(result)
    return result


def fit(xy, change, cov, background):
    """GLS temporal trend and propagated in-sample residual covariance."""
    xy, change, cov = (np.asarray(a, dtype=float) for a in (xy, change, cov))
    n = len(change)
    if (not 3 <= n <= MAX_ROWS or xy.shape != (n, 2) or change.shape != (n,)
            or cov.shape != (n, n) or not all(np.isfinite(a).all() for a in (xy, change, cov))
            or not np.allclose(cov, cov.T, rtol=1e-12, atol=1e-12)):
        raise ValueError("Invalid GLS inputs")
    np.linalg.cholesky(cov)
    origin = xy.mean(axis=0)
    design = np.ones((n, 1))
    if background == "plane":
        design = np.column_stack((design, (xy - origin) / 1000))
    elif background != "constant":
        raise ValueError("Unknown background")
    if np.linalg.matrix_rank(design) != design.shape[1]:
        raise ValueError("Rank-deficient background geometry")
    precision_design = np.linalg.solve(cov, design)
    coefficient_cov = np.linalg.inv(design.T @ precision_design)
    operator = coefficient_cov @ precision_design.T
    coefficients = operator @ change
    predicted = design @ coefficients
    residual = change - predicted
    residual_operator = np.eye(n) - design @ operator
    residual_cov = residual_operator @ cov @ residual_operator.T
    variance = np.diag(residual_cov)
    if variance.min() < -1e-8 * np.diag(cov).max():
        raise ValueError("Negative propagated residual variance")
    return dict(background=background, origin_utm_m=origin.tolist(),
                coefficients=coefficients.tolist(), coefficient_covariance=coefficient_cov.tolist(),
                predicted_microgal=predicted.tolist(), residual_microgal=residual.tolist(),
                residual_sd_microgal=np.sqrt(np.maximum(variance, 0)).tolist(),
                input_sd_microgal=np.sqrt(np.diag(cov)).tolist(),
                residual_rms_microgal=float(np.sqrt(np.mean(residual ** 2))))


def report(rows, points, plan):
    expected = repeat.plan_geometry(rows, points)
    if repeat.canonical(plan) != repeat.canonical(expected):
        raise ValueError("Plan differs from geometry-only replay")
    indices = expected["development_rows"]
    if not 3 <= len(indices) <= MAX_ROWS:
        raise ValueError("Development row limit")
    project = pyproj.Transformer.from_crs(6318, 6341, always_xy=True, allow_ballpark=False)
    xy, change, sd14, sd15 = [], [], [], []
    for i in indices:
        row = rows[i]
        xy.append(project.transform(repeat.number(row, "Long"), repeat.number(row, "Lat"), errcheck=True))
        change.append(repeat.number(row, "g_2015") - repeat.number(row, "g_2014"))
        sd14.append(repeat.number(row, "sd_2014"))
        sd15.append(repeat.number(row, "sd_2015"))
    results = []
    for name, rho, length, gamma in SCENARIOS:
        cov = covariance(xy, sd14, sd15, rho, length, gamma)
        for background in ("constant", "plane"):
            result = fit(xy, change, cov, background)
            results.append(dict(scenario=name, rho=rho, length_m=length,
                                epoch_correlation=gamma, **result))
    baseline = results[0]
    for result in results:
        result["max_background_shift_from_independent_constant_microgal"] = float(np.max(np.abs(
            np.array(result["predicted_microgal"]) - baseline["predicted_microgal"])))
        result["max_residual_sd_shift_from_independent_constant_microgal"] = float(np.max(np.abs(
            np.array(result["residual_sd_microgal"]) - baseline["residual_sd_microgal"])))
    return dict(schema="geophysics.sierra-vista-m02-sensitivity/v1",
                source_doi="10.5066/F7SQ8XHX", source_sha256={k: v[1] for k, v in repeat.source.PINS.items()},
                implementation_sha256=repeat.sha(Path(__file__).read_bytes()),
                dependency_sha256=dict(repeat=repeat.sha(Path(repeat.__file__).read_bytes()),
                    source_adapter=repeat.sha(Path(repeat.source.__file__).read_bytes())),
                plan_sha256=expected["plan_sha256"], development_source_rows=indices,
                numpy_version=np.__version__, pyproj_version=pyproj.__version__, proj_version=pyproj.proj_version_str,
                xy_utm_m=xy, change_microgal=change, sd_2014_microgal=sd14, sd_2015_microgal=sd15,
                scenarios=results, modelling_eligible=False,
                outer_values_decoded=False, independent_background=False,
                limitations=["Covariance correlations and length scales are hypothetical, not measured.",
                             "The background is fitted to development temporal changes, not an independent spatial gravity background.",
                             "Residual SDs condition on the assumed covariance and fitted trend; they exclude model discrepancy.",
                             "In-sample residual RMS is descriptive and is not held-out prediction error.",
                             "Network covariance, gravity reduction and receiver geometry remain unverified."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        rows, points = repeat.load(args.source_dir)
        if args.plan.is_symlink() or args.plan.stat().st_size > 1000000:
            raise ValueError("Invalid plan")
        plan = json.loads(repeat.external(args.plan).read_bytes())
        result = report(rows, points, plan)
        with repeat.external(args.output).open("xb") as stream:
            stream.write(repeat.canonical(result))
        print(json.dumps(dict(plan_sha256=result["plan_sha256"], scenarios=len(result["scenarios"]),
                              modelling_eligible=False)))
        return 0
    except (OSError, ValueError, UnicodeError, struct.error, np.linalg.LinAlgError,
            pyproj.exceptions.ProjError) as error:
        print(f"Sensitivity diagnostic failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
