from __future__ import annotations

import numpy as np
import pytest

from magnetic_profile_msw import (
    WernerError,
    fit_analytic_signal_window,
    synthesize_contact_analytic_signal,
)


def test_exact_two_contact_signal_recovers_physical_roots_and_residues() -> None:
    x = np.linspace(12_000.0, 24_000.0, 121)
    contacts = ((15_250.0, 850.0, 17.0 - 4.0j), (21_100.0, 1_650.0, -8.0 + 12.0j))
    signal = synthesize_contact_analytic_signal(x, contacts)

    result = fit_analytic_signal_window(x, signal, 2, max_relative_residual=1e-10)

    assert result.accepted, result.rejection_reason
    assert result.relative_l2_residual < 1e-12
    assert result.design_condition_number < 1e4
    np.testing.assert_allclose([root.distance_m for root in result.roots], [item[0] for item in contacts], atol=1e-6)
    np.testing.assert_allclose([root.depth_m for root in result.roots], [item[1] for item in contacts], atol=1e-6)
    np.testing.assert_allclose([root.residue_real + 1j * root.residue_imag for root in result.roots],
                               [item[2] for item in contacts], atol=1e-8)


def test_coordinate_translation_and_scale_do_not_change_physical_estimate() -> None:
    x = np.linspace(-600.0, 600.0, 81)
    contacts = ((-210.0, 95.0, 2.5 + 3.0j), (315.0, 180.0, -1.0 + 0.75j))
    signal = synthesize_contact_analytic_signal(x, contacts)
    base = fit_analytic_signal_window(x, signal, 2, max_relative_residual=1e-10)

    transformed_x = 1_700_000.0 + x * 250.0
    # A_t scales with coordinate distance; roots must map back to the same units.
    transformed_signal = signal / 250.0
    transformed = fit_analytic_signal_window(transformed_x, transformed_signal, 2, max_relative_residual=1e-10)

    assert base.accepted and transformed.accepted
    np.testing.assert_allclose([r.distance_m for r in base.roots],
                               [(r.distance_m - 1_700_000.0) / 250.0 for r in transformed.roots], atol=1e-7)
    np.testing.assert_allclose([r.depth_m for r in base.roots], [r.depth_m / 250.0 for r in transformed.roots], atol=1e-7)


def test_wrong_source_count_is_reported_by_residual_not_hidden() -> None:
    x = np.linspace(0.0, 10_000.0, 100)
    signal = synthesize_contact_analytic_signal(
        x, ((2_000.0, 400.0, 2.0 + 1.0j), (5_000.0, 900.0, -1.0 + 4.0j), (8_200.0, 1_100.0, 3.0 - 2.0j))
    )

    too_few = fit_analytic_signal_window(x, signal, 1, max_relative_residual=1e-5)
    correct = fit_analytic_signal_window(x, signal, 3, max_relative_residual=1e-8)

    assert not too_few.accepted
    assert too_few.rejection_reason in {"large_equation_residual", "ill_conditioned_design"}
    assert correct.accepted, correct.rejection_reason
    np.testing.assert_allclose([r.distance_m for r in correct.roots], [2_000.0, 5_000.0, 8_200.0], atol=1e-5)
    np.testing.assert_allclose([r.depth_m for r in correct.roots], [400.0, 900.0, 1_100.0], atol=1e-5)


@pytest.mark.parametrize(
    ("distance", "signal", "count"),
    [
        ([0.0, 1.0, 1.0, 3.0, 4.0, 5.0], [1j] * 6, 1),
        ([0.0, 1.0, 2.0, 3.0, 4.0], [1j] * 5, 2),
        ([0.0, 1.0, 2.0, 3.0, 4.0, float("nan")], [1j] * 6, 1),
    ],
)
def test_malformed_windows_are_refused(distance, signal, count) -> None:
    with pytest.raises(WernerError):
        fit_analytic_signal_window(distance, signal, count)


def test_above_surface_root_is_retained_but_fit_is_not_admitted() -> None:
    x = np.linspace(-500.0, 500.0, 61)
    signal = (2.0 + 1.0j) / (x + 40.0j)

    result = fit_analytic_signal_window(x, signal, 1, max_relative_residual=1e-10)

    assert not result.accepted
    assert result.rejection_reason == "root_not_below_observation_surface"
    assert result.roots[0].depth_m < 0.0
