import pytest

from scripts.physical_parent_receipt import release_frame
from tests.worker_accounting.test_protocol import Trace, LINUX, ATTEMPT, TOKEN, CORRECTION, encoded


def test_parent_release_requires_object_and_checked_totals():
    trace = Trace(LINUX)
    receipt = encoded(trace.finish())
    args = dict(attempt_id=ATTEMPT, object_token=TOKEN, method_id=CORRECTION,
                controller_ns=100, worker_ns=200, object_release_verified=True)
    frame = release_frame(receipt, **args)
    trace.session.accept_receipt(receipt)
    trace.session.accept_release(frame)
    assert trace.session.eligibility().protocol_eligible
    assert not trace.session.eligibility().runtime_authorized
    for change in (dict(object_release_verified=False), dict(controller_ns=99),
                   dict(worker_ns=5_000_000_000), dict(object_token=ATTEMPT)):
        with pytest.raises(ValueError):
            release_frame(receipt, **{**args, **change})
