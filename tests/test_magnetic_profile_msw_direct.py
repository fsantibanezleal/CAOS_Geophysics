from __future__ import annotations

import numpy as np
import pytest

from magnetic_profile_msw import synthesize_contact_analytic_signal
from magnetic_profile_msw_direct import DirectFitError, fit_contacts_variable_projection
from tools.m03.msw_direct_comparison import _errors


@pytest.mark.parametrize(
    "contacts",
    [
        ((-180.0, 90.0, 2.0 + 1.0j),),
        ((-280.0, 110.0, 2.0 + 1.0j), (260.0, 230.0, -1.0 + 2.0j)),
        ((-420.0, 130.0, 2.0 + 1.0j), (30.0, 260.0, -1.0 + 2.0j), (510.0, 390.0, 1.5 - 0.5j)),
    ],
)
def test_adversarial_independent_physical_pole_fit_recovers_exact_synthetic_contacts(contacts) -> None:
    x = np.linspace(-1_000.0, 1_000.0, 41)
    signal = synthesize_contact_analytic_signal(x, contacts)

    result = fit_contacts_variable_projection(x, signal, len(contacts), starts=12, max_nfev=600)

    assert result.converged
    assert result.forward_relative_l2_residual < 1e-7
    np.testing.assert_allclose(
        [root["distance_m"] for root in result.roots], [item[0] for item in contacts], atol=0.02,
    )
    np.testing.assert_allclose(
        [root["depth_positive_down_m"] for root in result.roots], [item[1] for item in contacts], atol=0.02,
    )
    np.testing.assert_allclose(
        [root["residue_real"] + 1j * root["residue_imag"] for root in result.roots],
        [item[2] for item in contacts], atol=1e-6,
    )
    assert len(result.starts) == 12


def test_adversarial_fit_refuses_invalid_source_counts_and_coordinate_order() -> None:
    x = np.linspace(0.0, 100.0, 22)
    signal = np.ones(x.size, dtype=np.complex128)

    with pytest.raises(DirectFitError, match="source_count"):
        fit_contacts_variable_projection(x, signal, True)
    with pytest.raises(DirectFitError, match="strictly increasing"):
        fit_contacts_variable_projection(x[::-1], signal, 1)


def test_adversarial_synthetic_comparison_reports_residue_errors_after_permutation_matching() -> None:
    contacts = ((10.0, 20.0, 1.5 - 0.25j), (30.0, 40.0, -2.0 + 3.0j))
    roots = [
        {"distance_m": 30.5, "depth_m": 39.5, "residue_real": -1.75, "residue_imag": 2.5},
        {"distance_m": 9.5, "depth_m": 20.5, "residue_real": 1.25, "residue_imag": 0.0},
    ]

    errors = _errors(roots, contacts)

    assert errors["root_count_matches_truth"]
    assert errors["maximum_absolute_residue_real_error"] == 0.25
    assert errors["maximum_absolute_residue_imag_error"] == 0.5
