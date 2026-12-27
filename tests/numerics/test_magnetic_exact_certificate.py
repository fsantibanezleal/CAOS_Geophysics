import copy
from pathlib import Path

import pytest

from magnetic_exact_certificate import certify
from magnetic_exact_fold import fit_exact_total


def test_frozen_exact_l2_certificate_recomputes_and_rejects_tampering():
    root = Path(__file__).resolve().parents[2]
    raw = (root / "tests/fixtures/magnetic_survey/generated/requests/S2-B-exact_total_anomaly_nT.json").read_bytes()
    fit = fit_exact_total(raw, -1, 1000.)
    assert fit["solver"]["status"] == "converged"
    result = certify(raw, fit)
    assert result["projected_gradient_inf"] <= result["gradient_limit"]
    assert result["global_optimum_certified"] is False
    changed = copy.deepcopy(fit)
    changed["solver"]["phi_engine"] += 1.
    with pytest.raises(ValueError, match="objective"):
        certify(raw, changed)
    changed = copy.deepcopy(fit)
    changed["fit_rows"].append(999999)
    with pytest.raises(ValueError, match="development-only"):
        certify(raw, changed)
