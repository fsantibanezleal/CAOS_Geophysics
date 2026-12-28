import pytest

from scripts.physical_receipt_builder import ObservedSession
from scripts.physical_accounting_protocol import Platform
from scripts.physical_counter_monitor import monitor
from scripts.physical_receipt_seal import seal_receipt
from scripts.physical_sample_journal import SampleJournal
from tests.worker_accounting.test_counter_monitor import Fixture
from tests.worker_accounting.test_protocol import ATTEMPT, TOKEN, encoded, start, release


@pytest.mark.parametrize('cancel', [False, True])
def test_observed_receipt_binds_monitored_journal_and_release(tmp_path, cancel):
    observed = ObservedSession(encoded(start()), Platform.LINUX_CGROUP2_X64_1, '7' * 64)
    observed.contained(0)
    observed.started_at(0)
    f = Fixture(cancel=cancel)
    journal = SampleJournal(tmp_path / 'samples', attempt_id=ATTEMPT, object_token=TOKEN,
                            platform=Platform.LINUX_CGROUP2_X64_1.value)
    try:
        decision = monitor(observed, f, f, attempt_id=ATTEMPT, object_token=TOKEN,
                           clock=lambda: f.now, wait=f.wait, journal=journal, control=f,
                           wall_ns=120_000_000_000)
        assert decision.phase == 'FINAL_CHECKED'
        receipt = observed.receipt(samples=journal.identity(), controller_cpu_ns=100,
                                   controller_wall_ns=f.now, peak_private_bytes=100,
                                   visibility_evidence_sha256='8' * 64)
        assert receipt['stop_reason'] == ('user_cancelled' if cancel else 'clean_exit')
        assert receipt['verdict'] == ('failed_control' if cancel else 'complete_within_budget')
        frame = seal_receipt(observed.session, journal, tmp_path / 'receipt', receipt)
        assert (tmp_path / 'receipt').read_bytes() == frame
        observed.session.accept_release(encoded(release(receipt)))
        assert observed.session.eligibility().protocol_eligible is (not cancel)
    finally:
        journal.close()


def test_receipt_cannot_precede_final_observation():
    observed = ObservedSession(encoded(start()), Platform.LINUX_CGROUP2_X64_1, '7' * 64)
    with pytest.raises(ValueError, match='accounting_transition_invalid'):
        observed.receipt(samples={}, controller_cpu_ns=0, controller_wall_ns=0,
                         peak_private_bytes=0, visibility_evidence_sha256='8' * 64)
