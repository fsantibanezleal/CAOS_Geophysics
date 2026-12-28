"""Focused corrected-IRLS adversarial controls."""
from tests.adversarial._existing_pytest_gate import run_existing

def test_adversarial_cir_01():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_corrected_original_positive')

def test_adversarial_cir_02():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_matrixfree_independent_jacobian')

def test_adversarial_cir_03():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_branch_disable')

def test_adversarial_cir_04():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_guard_reject')

def test_adversarial_cir_05():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_caps')

def test_adversarial_cir_06():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_ledger_replay')

def test_adversarial_cir_07():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_epoch_separation')

def test_adversarial_cir_08():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_actual_expired_tail_is_retained_and_replayed')

def test_adversarial_cir_09():
    run_existing('tests/numerics/test_gravity_irls_corrected.py::test_terminal_certificate_rejects_changed_input_and_replay_identities')

