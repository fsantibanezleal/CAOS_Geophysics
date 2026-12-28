import math
import os
from pathlib import Path

import pytest

from truxton_uncertainty import mean_variance, sensitivity


def test_equicorrelation_limits_and_invalid():
    assert mean_variance([1., 2.], 0) == 1.25
    assert mean_variance([1., 2.], 1) == 2.25
    assert mean_variance([1., 2.], .5) == 1.75
    for sigmas, rho in (([], 0), ([0], 0), ([math.nan], 0), ([1], -1), ([1], math.inf)):
        with pytest.raises(ValueError):
            mean_variance(sigmas, rho)


def test_actual_station_gravity_scenarios():
    root = os.environ.get("GEOPHYSICS_TRUXTON_SOURCE")
    if not root:
        pytest.skip("Set GEOPHYSICS_TRUXTON_SOURCE to the private pinned USGS download")
    root = Path(root)
    result = sensitivity(root / "Truxton_AdjustedGravity_tabular.csv",
                         root / "Truxton_AdjustedGravity_tabular.xml")
    values = [row["mean_sigma_mgal"] for row in result["cases"]]
    assert len(values) == 5 and all(a < b for a, b in zip(values, values[1:]))
    assert result["observed_covariance"] is None and result["cba_sigma"] is None
    assert not result["model_eligible"]
