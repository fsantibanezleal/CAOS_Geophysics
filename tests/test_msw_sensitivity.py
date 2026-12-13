from __future__ import annotations

import numpy as np
import pytest

from magnetic_profile_msw import WernerRoot, synthesize_contact_analytic_signal
from tools.m03.msw_sensitivity import _match_root_shift, _noise_study, _scan, _write_once


def test_root_matching_is_invariant_to_candidate_order() -> None:
    reference = (WernerRoot(10.0, 20.0, 1.0, 0.0), WernerRoot(30.0, 40.0, 0.0, 1.0))
    permuted = (WernerRoot(30.5, 39.5, 0.0, 1.0), WernerRoot(9.5, 20.5, 1.0, 0.0))

    horizontal, vertical = _match_root_shift(reference, permuted, 100.0)

    np.testing.assert_allclose(horizontal, [0.005, 0.005])
    np.testing.assert_allclose(vertical, [0.005, 0.005])


def test_adversarial_scan_matrix_reports_every_window_for_each_declared_offset() -> None:
    x = np.linspace(0.0, 1_000.0, 501)
    signal = synthesize_contact_analytic_signal(x, ((350.0, 70.0, 2.0 + 1.0j),))

    base = _scan(x, signal, sources=1, stride=16)
    shifted = _scan(x, signal, sources=1, stride=16, offset=8)

    assert base["start_offset_samples"] == 0
    assert shifted["start_offset_samples"] == 8
    assert base["attempted_windows"] == 11
    assert shifted["attempted_windows"] == 10
    assert base["accepted_windows"] + base["rejected_windows"] == base["attempted_windows"]


def test_adversarial_seeded_noise_sensitivity_repeats_exactly() -> None:
    x = np.linspace(0.0, 2_000.0, 1_001)
    signal = synthesize_contact_analytic_signal(
        x, ((600.0, 120.0, 2.0 + 1.0j), (1_350.0, 240.0, -1.0 + 2.0j),
            (1_750.0, 330.0, 1.5 - 0.5j)),
    )

    first = _noise_study(x, signal)
    second = _noise_study(x, signal)

    assert [row["complex_noise_rms_fraction"] for row in first] == [0.0, 0.005, 0.01, 0.02, 0.05]
    assert first == second
    assert first[0]["sampled_windows"] == 42


def test_adversarial_receipt_writer_refuses_overwrite_and_cleans_temporary_file(tmp_path) -> None:
    output = tmp_path / "receipt.json"
    _write_once(output, "first\n")

    with pytest.raises(FileExistsError):
        _write_once(output, "replacement\n")

    assert output.read_text(encoding="utf-8") == "first\n"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["receipt.json"]
