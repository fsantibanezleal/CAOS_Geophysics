import numpy as np
import pytest

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from inspect_fwi_receiver_fit import receiver_fit


def test_receiver_fit_pools_energy_and_keeps_signed_error():
    observed = np.array([[[1, 1], [2, 2], [0, 0]], [[4, 4], [1, 1], [1, 1]]], dtype=np.float32)
    predicted = np.array([[[0, 0], [1, 1], [1, 1]], [[2, 2], [1, 1], [0, 0]]], dtype=np.float32)
    manifest = {"id": "control", "active_receivers": [True, False, True], "request": {"acquisition": {
        "dt_s": .0005, "sources_m": [[300, 75], [800, 75]],
        "receivers_m": [[75, 75], [100, 75], [125, 75]]}}}
    arrays = {"observed": observed, "fwi-l2-predicted": predicted, "fwi-multiscale-predicted": observed.copy()}
    result = receiver_fit(manifest, arrays)
    method = result["methods"]["fwi-l2"]
    assert method["pooled"]["fitted"]["relative_mse"] == 14 / 36
    assert method["pooled"]["withheld"]["relative_mse"] == .2
    assert method["traces"][2]["relative_mse"] is None
    assert method["traces"][2]["mean_signed_residual"] == -1
    assert receiver_fit(manifest, arrays, 1, 2)["sample_interval"] == [1, 2]
    with pytest.raises(ValueError):
        receiver_fit(manifest, arrays, 2, 2)
