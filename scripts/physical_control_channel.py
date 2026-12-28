"""Bounded nonblocking private control stream for a physical attempt.

The caller owns the nonblocking read descriptor and its peer. A missing peer,
partial frame at EOF, malformed message or heartbeat expiry fails closed.
"""
import os

from scripts.physical_accounting_protocol import RecordKind, decode_record

FRAME_BYTES = 1024
HEARTBEAT_GRACE_NS = 500_000_000
TOTAL_BYTES = 16384


class ControlLost(ValueError):
    pass


class ControlChannel:
    def __init__(self, fd, *, attempt_id, clock):
        if type(fd) is not int or fd < 0 or os.get_blocking(fd):
            raise ValueError('accounting_protocol_invalid')
        self.fd, self.attempt, self.clock = fd, attempt_id, clock
        self.last = clock()
        self.buffer = bytearray()
        self.total = 0
        self.failed = False

    def poll(self):
        if self.failed:
            raise ControlLost('worker_lost')
        try:
            now = self.clock()
            if type(now) is not int or now < self.last or now - self.last > HEARTBEAT_GRACE_NS:
                raise ControlLost('worker_lost')
            if b'\n' not in self.buffer:
                try:
                    chunk = os.read(self.fd, min(FRAME_BYTES + 1 - len(self.buffer), TOTAL_BYTES + 1 - self.total))
                except BlockingIOError:
                    return None
                if not chunk:
                    raise ControlLost('worker_lost')
                self.total += len(chunk)
                self.buffer.extend(chunk)
                if self.total > TOTAL_BYTES:
                    raise ValueError('accounting_bounds_exceeded')
            if b'\n' not in self.buffer:
                if len(self.buffer) > FRAME_BYTES:
                    raise ValueError('accounting_bounds_exceeded')
                return None
            line, _, rest = self.buffer.partition(b'\n')
            if not line or len(line) > FRAME_BYTES:
                raise ValueError('accounting_protocol_invalid')
            frame = bytes(line)
            record = decode_record(RecordKind.CONTROL, frame)
            if record.attempt_id != self.attempt:
                raise ValueError('accounting_identity_mismatch')
            self.buffer = bytearray(rest)
            self.last = now
            return frame
        except Exception:
            self.failed = True
            raise
