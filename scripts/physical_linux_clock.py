"""Checked Linux x86-64 monotonic elapsed clock for a private attempt."""
import ctypes
import platform
import sys

I64_MAX = 2**63 - 1


class Timespec(ctypes.Structure):
    _fields_ = [('seconds', ctypes.c_long), ('nanoseconds', ctypes.c_long)]


def timespec_ns(value):
    sec, ns = value.seconds, value.nanoseconds
    if sec < 0 or not 0 <= ns < 1_000_000_000 or sec > (I64_MAX - ns) // 1_000_000_000:
        raise ValueError('accounting_counter_overflow')
    return sec * 1_000_000_000 + ns


class LinuxElapsedClock:
    def __init__(self):
        if (sys.platform != 'linux' or platform.machine() != 'x86_64' or ctypes.sizeof(Timespec) != 16
                or ctypes.sizeof(ctypes.c_long) != 8):
            raise ValueError('accounting_admission_closed')
        self._libc = ctypes.CDLL(None, use_errno=True)
        self._read = self._libc.clock_gettime
        self._read.argtypes = [ctypes.c_int, ctypes.POINTER(Timespec)]
        self._read.restype = ctypes.c_int
        self._origin = self._last = self._now()

    def _now(self):
        result = Timespec()
        if self._read(1, ctypes.byref(result)) != 0:  # CLOCK_MONOTONIC
            raise ValueError('accounting_counter_invalid')
        return timespec_ns(result)

    def __call__(self):
        now = self._now()
        if now < self._last:
            raise ValueError('accounting_counter_invalid')
        self._last = now
        return now - self._origin
