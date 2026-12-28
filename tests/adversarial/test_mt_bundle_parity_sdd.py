"""Adversarial gates for MT exported prediction/residual identity."""

from tests.adversarial._existing_pytest_gate import run_existing


def test_adversarial_mt_bundle_parity_contract():
    run_existing(
        "tests/api/test_online_mt.py::test_bundle_roundtrip_and_wrong_principal",
        "tests/api/test_online_mt.py::test_bundle_near_zero_residual_uses_exported_prediction",
    )
