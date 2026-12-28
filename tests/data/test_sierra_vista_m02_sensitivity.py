import copy
import os
from pathlib import Path

import numpy as np
import pytest

import sierra_vista_m02_sensitivity as sensitivity


XY = np.array([[0., 0.], [1000., 0.], [0., 1000.], [1000., 1000.]])


def test_covariance_independence_and_shared_epoch_algebra():
    sd14, sd15 = np.full(4, 3.), np.full(4, 4.)
    independent = sensitivity.covariance(XY, sd14, sd15, 0, 5000, 0)
    np.testing.assert_allclose(independent, 25 * np.eye(4))
    correlated = sensitivity.covariance(XY, sd14, sd15, 0.5, 5000, 0.5)
    distance = np.linalg.norm(XY[:, None] - XY[None, :], axis=2)
    correlation = 0.5 * np.eye(4) + 0.5 * np.exp(-distance / 5000)
    np.testing.assert_allclose(correlated, 13 * correlation)
    assert np.linalg.eigvalsh(correlated).min() > 0
    with pytest.raises(ValueError):
        sensitivity.covariance(XY, sd14, sd15, 1, 5000, 0)
    with pytest.raises(ValueError):
        sensitivity.covariance(XY, sd14 * 0, sd15, 0, 5000, 0)


def test_gls_constant_residual_variance_and_exact_plane():
    cov = 25 * np.eye(4)
    result = sensitivity.fit(XY, [1, 2, 3, 4], cov, "constant")
    np.testing.assert_allclose(result["predicted_microgal"], 2.5)
    np.testing.assert_allclose(np.square(result["residual_sd_microgal"]), 25 * 0.75)
    plane = sensitivity.fit(XY, [1, 3, 4, 6], cov, "plane")
    np.testing.assert_allclose(plane["residual_microgal"], 0, atol=1e-12)
    np.testing.assert_allclose(plane["coefficients"], [3.5, 2, 3], atol=1e-12)
    with pytest.raises(ValueError, match="Rank-deficient"):
        sensitivity.fit(np.zeros((4, 2)), [1, 2, 3, 4], cov, "plane")


@pytest.mark.skipif(not os.environ.get("GEOPHYSICS_SIERRA_VISTA_SOURCE_DIR"),
                    reason="external pinned USGS source not supplied")
def test_actual_source_and_outer_isolation():
    rows, points = sensitivity.repeat.load(Path(os.environ["GEOPHYSICS_SIERRA_VISTA_SOURCE_DIR"]))
    plan = sensitivity.repeat.plan_geometry(rows, points)
    baseline = sensitivity.report(rows, points, plan)
    assert len(baseline["development_source_rows"]) == 41
    assert len(baseline["scenarios"]) == 8
    assert baseline["modelling_eligible"] is False
    changed = copy.deepcopy(rows)
    for i in plan["outer_rows"]:
        for field in ("g_2014", "g_2015", "sd_2014", "sd_2015"):
            changed[i][field] = b"sealed"
    assert sensitivity.report(changed, points, plan) == baseline
    altered = copy.deepcopy(plan)
    altered["development_rows"].append(plan["outer_rows"][0])
    with pytest.raises(ValueError, match="geometry-only"):
        sensitivity.report(rows, points, altered)
