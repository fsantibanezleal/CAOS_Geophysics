from __future__ import annotations

import numpy as np
import pytest

from magnetic_profile_msw import (
    WernerError,
    WernerRoot,
    cluster_werner_roots,
    fit_analytic_signal_window,
    scan_analytic_signal_profile,
    synthesize_contact_analytic_signal,
)


def test_exact_two_contact_signal_recovers_physical_roots_and_residues() -> None:
    x = np.linspace(12_000.0, 24_000.0, 121)
    contacts = ((15_250.0, 850.0, 17.0 - 4.0j), (21_100.0, 1_650.0, -8.0 + 12.0j))
    signal = synthesize_contact_analytic_signal(x, contacts)

    result = fit_analytic_signal_window(x, signal, 2, max_relative_residual=1e-10)

    assert result.accepted, result.rejection_reason
    assert result.relative_l2_residual < 1e-12
    assert result.forward_relative_l2_residual is not None
    assert result.forward_relative_l2_residual < 1e-12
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


def test_adversarial_wrong_source_count_is_reported_by_residual_not_hidden() -> None:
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


def test_deterministic_two_percent_noise_reports_reconstruction_misfit_and_root_shift() -> None:
    x = np.linspace(-1_000.0, 1_000.0, 81)
    contacts = ((-210.0, 95.0, 2.5 + 3.0j), (315.0, 180.0, -1.0 + 0.75j))
    clean = synthesize_contact_analytic_signal(x, contacts)
    rng = np.random.default_rng(20261213)
    noise = (rng.normal(size=x.size) + 1j * rng.normal(size=x.size)) * (
        0.02 * np.sqrt(np.mean(np.abs(clean) ** 2)) / np.sqrt(2.0)
    )

    result = fit_analytic_signal_window(x, clean + noise, 2)

    assert result.accepted, result.rejection_reason
    assert result.forward_relative_l2_residual is not None
    assert 0.0 < result.forward_relative_l2_residual < 0.05
    np.testing.assert_allclose([root.distance_m for root in result.roots], [-210.0, 315.0], atol=5.0)
    np.testing.assert_allclose([root.depth_m for root in result.roots], [95.0, 180.0], atol=12.0)


@pytest.mark.parametrize(
    ("distance", "signal", "count"),
    [
        ([0.0, 1.0, 1.0, 3.0, 4.0, 5.0], [1j] * 6, 1),
        ([0.0, 1.0, 2.0, 3.0, 4.0], [1j] * 5, 2),
        ([0.0, 1.0, 2.0, 3.0, 4.0, float("nan")], [1j] * 6, 1),
    ],
)
def test_adversarial_malformed_windows_are_refused(distance, signal, count) -> None:
    with pytest.raises(WernerError):
        fit_analytic_signal_window(distance, signal, count)


def test_adversarial_above_surface_root_is_retained_but_fit_is_not_admitted() -> None:
    x = np.linspace(-500.0, 500.0, 61)
    signal = (2.0 + 1.0j) / (x + 40.0j)

    result = fit_analytic_signal_window(x, signal, 1, max_relative_residual=1e-10)

    assert not result.accepted
    assert result.rejection_reason == "root_not_below_observation_surface"
    assert result.roots[0].depth_m < 0.0


def test_profile_scan_records_overlapping_window_support_and_failed_solves() -> None:
    x = np.linspace(0.0, 10_000.0, 201)
    signal = synthesize_contact_analytic_signal(
        x, ((2_500.0, 500.0, 5.0 + 2.0j), (7_500.0, 850.0, -3.0 + 4.0j))
    )
    result = scan_analytic_signal_profile(
        x, signal, 2, window_samples=22, sample_stride=2, window_advance=2,
        max_relative_residual=1e-8,
    )

    assert result.attempted_windows == 80
    assert result.accepted_windows > 0
    assert result.accepted_windows + sum(result.rejected_reasons.values()) == result.attempted_windows
    assert result.sample_count_per_window == 22
    assert result.sample_stride == result.window_advance == 2
    assert result.candidates
    assert result.maximum_forward_relative_l2_residual is not None


@pytest.mark.parametrize(
    ("source_count", "window_samples", "sample_stride", "window_advance"),
    [
        (True, 22, 1, 1),
        (2, 22.0, 1, 1),
        (2, 22, 0, 1),
        (2, 22, 1, True),
    ],
)
def test_profile_scan_refuses_malformed_parameter_types(source_count, window_samples, sample_stride, window_advance) -> None:
    x = np.linspace(0.0, 100.0, 101)
    signal = synthesize_contact_analytic_signal(x, ((50.0, 10.0, 2.0 + 1.0j),))

    with pytest.raises(WernerError):
        scan_analytic_signal_profile(
            x, signal, source_count, window_samples=window_samples,
            sample_stride=sample_stride, window_advance=window_advance,
        )


def test_depth_scaled_cluster_rule_retains_support_and_rejects_singletons() -> None:
    roots = [
        WernerRoot(100.0 + dx, 200.0 + dz, 0.0, 0.0)
        for dx, dz in ((0.0, 0.0), (5.0, 1.0), (-4.0, -2.0), (2.0, 3.0), (-1.0, 4.0))
    ]
    roots.append(WernerRoot(500.0, 200.0, 0.0, 0.0))

    clusters = cluster_werner_roots(roots, radius_fraction=0.15, minimum_population=5)

    assert len(clusters) == 2
    assert clusters[0].candidate_count == 5
    assert clusters[0].retained_by_minimum
    assert clusters[0].distance_m == pytest.approx(100.4)
    assert clusters[0].depth_m == pytest.approx(201.2)
    assert clusters[0].distance_spread_m == 9.0
    assert clusters[0].depth_spread_m == 6.0
    assert clusters[1].candidate_count == 1
    assert not clusters[1].retained_by_minimum


def test_depth_scaled_cluster_rule_has_explicit_adversarial_limits() -> None:
    roots = [WernerRoot(float(index), 100.0, 0.0, 0.0) for index in range(4)]
    with pytest.raises(WernerError, match="pair-check limit"):
        cluster_werner_roots(roots, radius_fraction=1.0, max_pair_checks=2)
    with pytest.raises(WernerError, match="positive depths"):
        cluster_werner_roots([WernerRoot(0.0, 0.0, 0.0, 0.0)])
    with pytest.raises(WernerError, match="radius_fraction"):
        cluster_werner_roots(roots, radius_fraction=0.0)
