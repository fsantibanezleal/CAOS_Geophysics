"""Independent clean/observed forward-error controls."""
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from analyze_m12_calibration_forward import analyze, forward_errors  # noqa: E402


def test_forward_separates_noise_from_clean_error():
    truth = np.full((1, 16, 16), 2000.)
    estimate = np.full_like(truth, 2500.)
    q = np.zeros((2, 256))
    q[0, 0], q[1, 1] = 10., 20.
    clean = np.array([[.005, .010]])
    observed = clean + np.array([[.001, -.002]])
    data = {"velocity": truth, "observed": observed, "acquisition": ["A"]}
    result = forward_errors(data, estimate, {"A": {"oracle": q}})
    assert result["clean_rmse_ms"][0] == pytest.approx(np.sqrt((1**2 + 2**2) / 2))
    assert result["noise_mse_ms2"][0] == pytest.approx(2.5)
    assert result["observed_rmse_ms"][0]**2 + result["noise_mse_ms2"][0] + result["cross_term_ms2"][0] == pytest.approx(2.5)
    assert result["observed_rmse_ms"][0] != pytest.approx(result["clean_rmse_ms"][0])
    with pytest.raises(ValueError, match="invalid"):
        forward_errors(data, -estimate, {"A": {"oracle": q}})


def test_unpinned_artifacts_are_rejected(tmp_path):
    (tmp_path / "intent.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="frozen artifact"):
        analyze(tmp_path)
