"""Private Linux counter-to-protocol adapter. Does not launch or admit jobs.

The caller owns the retained group FD, pins the native library and establishes
the approved kernel registry and containment context independently.
"""
from __future__ import annotations

import ctypes
import json


class Counter(ctypes.Structure):
    _fields_ = [('usage_usec', ctypes.c_uint64), ('user_usec', ctypes.c_uint64),
                ('system_usec', ctypes.c_uint64), ('cpu_ns', ctypes.c_int64)]


class LinuxCounter:
    def __init__(self, library, *, group_fd, device, inode, registry, attempt_id, object_token,
                 clock):
        if (type(group_fd) is not int or group_fd < 0 or type(device) is not int or not 0 <= device < 2**64
                or type(inode) is not int or not 0 < inode < 2**64 or type(registry) is not int
                or registry not in (0, 1, 2)):
            raise ValueError('accounting_identity_mismatch')
        self._library = library
        self._read = library.pa_linux_read
        self._read.argtypes = [ctypes.c_int, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_int, ctypes.POINTER(Counter)]
        self._read.restype = ctypes.c_int
        self._group = group_fd, device, inode, registry
        self._attempt, self._token, self._clock = attempt_id, object_token, clock
        self._sequence = 0

    def sample(self, *, populated, root_reaped, adopted_reaped):
        """Read native charge; lifecycle facts must be independently established.

        The clock returns nanoseconds elapsed since the attempt's prelaunch
        origin, matching the protocol's wall budget. No counter is returned on failure.
        """
        if (type(populated) is not int or populated not in (0, 1) or type(root_reaped) is not bool
                or type(adopted_reaped) is not bool):
            raise ValueError('accounting_counter_invalid')
        before = self._clock()
        result = Counter()
        status = self._read(*self._group, ctypes.byref(result))
        after = self._clock()
        if status != 0 or type(before) is not int or type(after) is not int or after < before or before < 0:
            raise ValueError('accounting_counter_invalid')
        from scripts.physical_accounting_protocol import linux_cpu_ns
        if result.cpu_ns != linux_cpu_ns(result.usage_usec, result.user_usec, result.system_usec):
            raise ValueError('accounting_counter_invalid')
        if self._sequence >= 2**64 - 1:
            raise ValueError('accounting_transition_invalid')
        sequence = self._sequence + 1
        frame = dict(schema='physical-accounting-sample-1', attempt_id=self._attempt, object_token=self._token,
                     sequence=sequence, platform='linux-cgroup2-x64-1', monotonic_ns=after,
                     query_duration_ns=after-before, native=dict(usage_usec=result.usage_usec,
                     user_usec=result.user_usec, system_usec=result.system_usec), cpu_ns=result.cpu_ns,
                     active=dict(populated=populated, root_reaped=root_reaped, adopted_reaped=adopted_reaped))
        encoded = json.dumps(frame, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')
        from scripts.physical_accounting_protocol import RecordKind, decode_record
        decode_record(RecordKind.SAMPLE, encoded)
        self._sequence = sequence
        return encoded
