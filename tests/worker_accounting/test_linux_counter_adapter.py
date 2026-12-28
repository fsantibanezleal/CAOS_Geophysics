import ctypes
import json

import pytest

from scripts.physical_linux_counter import Counter, LinuxCounter
from scripts.physical_accounting_protocol import Platform, ProtocolSession

ATTEMPT = '11111111-1111-4111-8111-111111111111'
JOB = '22222222-2222-4222-8222-222222222222'
TOKEN = '33333333-3333-4333-8333-333333333333'


class Read:
    def __init__(self):
        self.status = 0

    def __call__(self, fd, device, inode, registry, output):
        assert (fd, device, inode, registry) == (4, 5, 6, 1)
        if self.status:
            return self.status
        ptr = ctypes.cast(output, ctypes.POINTER(Counter))
        ptr[0] = Counter(10, 6, 3, 10000)
        return 0


class Library:
    def __init__(self):
        self.pa_linux_read = Read()


def test_adapter_frames_consume_in_protocol_and_do_not_advance_on_failure():
    from tests.worker_accounting.test_protocol import start, encoded
    lib = Library()
    times = iter([10, 20, 30, 40, 50, 60])
    counter = LinuxCounter(lib, group_fd=4, device=5, inode=6, registry=1,
                           attempt_id=ATTEMPT, object_token=TOKEN, clock=lambda: next(times))
    session = ProtocolSession.from_start(encoded(start()), Platform.LINUX_CGROUP2_X64_1, '7' * 64)
    session.assert_contained(ATTEMPT, TOKEN, 0)
    session.assert_started(ATTEMPT, TOKEN, 0)
    lib.pa_linux_read.status = 2
    with pytest.raises(ValueError, match='counter_invalid'):
        counter.sample(populated=1, root_reaped=False, adopted_reaped=False)
    lib.pa_linux_read.status = 0
    frame = counter.sample(populated=1, root_reaped=False, adopted_reaped=False)
    assert json.loads(frame)['sequence'] == 1
    assert not session.consume_sample(frame).computation_failed


def test_invalid_lifecycle_and_clock_are_rejected():
    counter = LinuxCounter(Library(), group_fd=4, device=5, inode=6, registry=1,
                           attempt_id=ATTEMPT, object_token=TOKEN, clock=iter([2, 1]).__next__)
    with pytest.raises(ValueError):
        counter.sample(populated=True, root_reaped=False, adopted_reaped=False)
    with pytest.raises(ValueError):
        counter.sample(populated=1, root_reaped=False, adopted_reaped=False)
