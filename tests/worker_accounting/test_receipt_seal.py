import hashlib

import pytest

from scripts.physical_receipt_seal import seal_receipt
from scripts.physical_sample_journal import SampleJournal
from tests.worker_accounting.test_protocol import Trace, LINUX, ATTEMPT, TOKEN, release, encoded


def prepared(tmp_path):
    trace = Trace(LINUX)
    trace.finish()
    journal = SampleJournal(tmp_path / 'samples', attempt_id=ATTEMPT, object_token=TOKEN, platform=LINUX)
    for frame in trace.frames:
        journal.append(frame)
    return trace, journal


def test_sealed_receipt_matches_protocol_and_release(tmp_path):
    trace, journal = prepared(tmp_path)
    receipt = trace.receipt()
    frame = seal_receipt(trace.session, journal, tmp_path / 'receipt', receipt)
    assert (tmp_path / 'receipt').read_bytes() == frame
    assert trace.session.phase == 'RECEIPT_BOUND'
    acknowledgment = release(receipt)
    assert acknowledgment['receipt_sha256'] == hashlib.sha256(frame).hexdigest()
    trace.session.accept_release(encoded(acknowledgment))
    assert trace.session.eligibility().protocol_eligible
    assert not trace.session.eligibility().runtime_authorized


def test_mismatched_journal_does_not_publish(tmp_path):
    trace, journal = prepared(tmp_path)
    receipt = trace.receipt()
    receipt['samples']['sha256'] = '0' * 64
    with pytest.raises(ValueError, match='counter_invalid'):
        seal_receipt(trace.session, journal, tmp_path / 'receipt', receipt)
    assert not (tmp_path / 'receipt').exists()
