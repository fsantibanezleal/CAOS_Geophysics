import os

import pytest

from scripts.physical_control_channel import ControlChannel, ControlLost, HEARTBEAT_GRACE_NS
from tests.worker_accounting.test_protocol import ATTEMPT, control, encoded


@pytest.fixture
def pipe():
    read, write = os.pipe()
    os.set_blocking(read, False)
    try:
        yield read, write
    finally:
        os.close(read)
        try:
            os.close(write)
        except OSError:
            pass


def test_fragmented_and_batched_frames(pipe):
    read, write = pipe
    now = [0]
    channel = ControlChannel(read, attempt_id=ATTEMPT, clock=lambda: now[0])
    a, b = encoded(control()), encoded(control(2, 'cancel'))
    os.write(write, a[:10])
    assert channel.poll() is None
    os.write(write, a[10:] + b'\n' + b + b'\n')
    assert channel.poll() == a
    assert channel.poll() == b
    now[0] += HEARTBEAT_GRACE_NS + 1
    with pytest.raises(ControlLost):
        channel.poll()


def test_eof_and_wrong_identity_fail_closed(pipe):
    read, write = pipe
    channel = ControlChannel(read, attempt_id=ATTEMPT, clock=lambda: 0)
    bad = control()
    bad['attempt_id'] = '44444444-4444-4444-8444-444444444444'
    os.write(write, encoded(bad) + b'\n')
    with pytest.raises(ValueError, match='identity'):
        channel.poll()
    with pytest.raises(ControlLost):
        channel.poll()
