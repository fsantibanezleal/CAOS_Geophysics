"""Synthetic protocol replay only. No native cgroup or guardian is exercised."""

from dataclasses import replace

import pytest

from app.m01_linux_qualification import M01AccountingExpectation, qualify_m01_linux_trace
from test_protocol import Trace, LINUX, WINDOWS, CORRECTION, TRANSFORM, encoded, release


def fixture(platform=LINUX, method=CORRECTION):
    trace = Trace(platform, method)
    receipt = trace.finish()
    start = trace.start
    expected = M01AccountingExpectation(**{name: start[name] for name in (
        'method_id', 'attempt_id', 'job_id', 'object_token', 'input_sha256', 'request_sha256',
        'source_commit', 'runtime_sha256', 'module_set_sha256', 'profile_sha256')}, controller_sha256='7'*64)
    events = (('contained', 0), ('started', 0), ('sample', trace.frames[0]),
              ('drained', (10000000, 20000000, True, 0))) + tuple(
                  ('final_sample', frame) for frame in trace.frames[1:])
    return expected, encoded(start), events, encoded(receipt), encoded(release(receipt))


@pytest.mark.parametrize('method', [CORRECTION, TRANSFORM])
def test_linux_consistency_never_grants_authority(method):
    result = qualify_m01_linux_trace(*fixture(method=method))
    assert result.runtime_authorized is False
    assert result.native_containment_verified is False
    assert len(result.receipt_sha256) == 64


def test_rejects_different_attempt_or_runtime():
    expected, *trace = fixture()
    for field in ('attempt_id', 'runtime_sha256', 'source_commit', 'controller_sha256'):
        with pytest.raises(ValueError):
            qualify_m01_linux_trace(replace(expected, **{field: '0'*64}), *trace)


def test_rejects_windows_and_incomplete_or_unbound_evidence():
    with pytest.raises(ValueError):
        qualify_m01_linux_trace(*fixture(platform=WINDOWS))
    expected, start, events, receipt, ack = fixture()
    with pytest.raises(ValueError):
        qualify_m01_linux_trace(expected, start, events[:-1], receipt, ack)
    with pytest.raises(ValueError):
        qualify_m01_linux_trace(expected, start, events, receipt, ack.replace(b'33333333', b'99999999'))
    with pytest.raises(ValueError):
        qualify_m01_linux_trace(expected, start, events[:3] + (('drained', (10000000, 20000000, False, 0)),)
                                + events[4:], receipt, ack)


def test_rejects_unbounded_or_unknown_events():
    expected, start, events, receipt, ack = fixture()
    with pytest.raises(ValueError, match='m01_qualification_bounds'):
        qualify_m01_linux_trace(expected, start, events * 5000, receipt, ack)
    with pytest.raises(ValueError, match='m01_qualification_event'):
        qualify_m01_linux_trace(expected, start, (('host_admitted', True),), receipt, ack)
