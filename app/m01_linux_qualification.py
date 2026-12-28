"""Replay supplied M01 Linux accounting evidence without granting authority.

Native lifecycle and counter primitives do not establish an exclusive delegated
cgroup, guardian, durable receipt or host qualification by themselves. This
adapter checks protocol consistency only. It never launches or authorizes work.
"""

from dataclasses import dataclass
from hashlib import sha256

from app.physical_contract import CORRECTION, TRANSFORM, require
from scripts.physical_accounting_protocol import (Platform, ProtocolError, ProtocolSession, RecordKind,
                                                  decode_record)


@dataclass(frozen=True)
class M01AccountingExpectation:
    """Identity supplied by the caller's independently selected attempt context."""
    method_id: str
    attempt_id: str
    job_id: str
    object_token: str
    input_sha256: str
    request_sha256: str
    source_commit: str
    runtime_sha256: str
    module_set_sha256: str
    profile_sha256: str
    controller_sha256: str


@dataclass(frozen=True)
class M01LinuxQualification:
    receipt_sha256: str
    request_sha256: str
    source_commit: str

    @property
    def runtime_authorized(self):
        return False

    @property
    def native_containment_verified(self):
        return False


def qualify_m01_linux_trace(expected, start, events, receipt, release):
    """Validate one clean supplied trace against an expected identity.

    Events are a bounded tuple of (kind, value). Contained/started values are
    timestamps, sample/final_sample values are encoded protocol frames, and
    drained is (stopped_ns, drained_ns, empty_verified, root_exit_code).
    The assertions are supplied data and cannot prove OS observations.
    """
    try:
        return _qualify(expected, start, events, receipt, release)
    except ProtocolError:
        raise ValueError('m01_qualification_protocol') from None


def _qualify(expected, start, events, receipt, release):
    require(type(expected) is M01AccountingExpectation and expected.method_id in (CORRECTION, TRANSFORM),
            'm01_qualification_identity')
    require(type(events) is tuple and len(events) <= 32773, 'm01_qualification_bounds')
    record = decode_record(RecordKind.START, start)
    for name in ('method_id', 'attempt_id', 'job_id', 'object_token', 'input_sha256',
                 'request_sha256', 'source_commit', 'runtime_sha256', 'module_set_sha256', 'profile_sha256'):
        require(getattr(record, name) == getattr(expected, name), 'm01_qualification_identity')
    session = ProtocolSession.from_start(start, Platform.LINUX_CGROUP2_X64_1, expected.controller_sha256)
    total = 0
    for event in events:
        require(type(event) is tuple and len(event) == 2, 'm01_qualification_event')
        kind, value = event
        if kind in ('contained', 'started'):
            fn = session.assert_contained if kind == 'contained' else session.assert_started
            decision = fn(expected.attempt_id, expected.object_token, value)
        elif kind == 'drained':
            require(type(value) is tuple and len(value) == 4, 'm01_qualification_event')
            decision = session.assert_drained(expected.attempt_id, expected.object_token, *value)
        elif kind in ('sample', 'final_sample'):
            require(type(value) is bytes and len(value) <= 4096, 'm01_qualification_bounds')
            total += len(value) + 1
            require(total <= 16777216, 'm01_qualification_bounds')
            decision = (session.consume_sample(value) if kind == 'sample'
                        else session.consume_final_sample(value))
        else:
            raise ValueError('m01_qualification_event')
        require(not decision.computation_failed and not decision.stop_required, 'm01_qualification_failed')
    decision = session.accept_receipt(receipt)
    require(not decision.computation_failed and not decision.stop_required, 'm01_qualification_failed')
    decision = session.accept_release(release)
    require(not decision.computation_failed and not decision.stop_required, 'm01_qualification_failed')
    decoded = decode_record(RecordKind.RECEIPT, receipt)
    require(decoded.platform == Platform.LINUX_CGROUP2_X64_1.value and session.eligibility().protocol_eligible,
            'm01_qualification_failed')
    return M01LinuxQualification(sha256(receipt).hexdigest(), expected.request_sha256, expected.source_commit)
