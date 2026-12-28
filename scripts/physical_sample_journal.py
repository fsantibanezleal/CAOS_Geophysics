"""Exclusive bounded private sample journal for an owned attempt directory.

The caller retains the directory and owns cleanup. Failures leave the partial
file intact for recovery. The journal does not establish OS authority.
"""
import hashlib
import os

from scripts.physical_accounting_protocol import RecordKind, decode_record

MAX_RECORDS = 32768
MAX_BYTES = 16 * 1024 * 1024


class SampleJournal:
    def __init__(self, path, *, attempt_id, object_token, platform):
        self.attempt, self.token, self.platform = attempt_id, object_token, platform
        self.count, self.size, self.digest = 0, 0, hashlib.sha256()
        self.failed = False
        self.stream = open(path, 'xb', buffering=0)

    def append(self, frame):
        if self.failed or self.stream.closed:
            raise ValueError('accounting_transition_invalid')
        try:
            record = decode_record(RecordKind.SAMPLE, frame)
            if (record.attempt_id != self.attempt or record.object_token != self.token
                    or record.platform != self.platform or record.sequence != self.count + 1):
                raise ValueError('accounting_identity_mismatch')
            if self.count >= MAX_RECORDS or self.size + len(frame) + 1 > MAX_BYTES:
                raise ValueError('accounting_bounds_exceeded')
            line = frame + b'\n'
            if self.stream.write(line) != len(line):
                raise OSError('accounting_receipt_unavailable')
            self.digest.update(line)
            self.count += 1
            self.size += len(line)
        except Exception:
            self.failed = True
            raise

    def seal(self):
        if self.failed or self.stream.closed:
            raise ValueError('accounting_transition_invalid')
        try:
            os.fsync(self.stream.fileno())
            self.stream.close()
        except Exception:
            self.failed = True
            raise
        return self.identity()

    def identity(self):
        """Return the current streaming identity; sealing must still verify durability."""
        if self.failed:
            raise ValueError('accounting_transition_invalid')
        return dict(sha256=self.digest.hexdigest(), record_count=self.count, byte_count=self.size)

    def close(self):
        self.stream.close()
