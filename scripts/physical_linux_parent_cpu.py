"""Linux x86-64 SELF CPU accounting for private controller/worker overhead.

No child CPU is included. A worker and controller each retain their own
baseline; the caller must bind and authenticate their separate reports.
"""
import ctypes
import platform
import sys

I64_MAX = 2**63 - 1


class Timeval(ctypes.Structure):
    _fields_ = [('seconds', ctypes.c_long), ('microseconds', ctypes.c_long)]


class Rusage(ctypes.Structure):
    _fields_ = [('user', Timeval), ('system', Timeval)] + [
        (name, ctypes.c_long) for name in ('maxrss', 'ixrss', 'idrss', 'isrss', 'minflt', 'majflt',
            'nswap', 'inblock', 'oublock', 'msgsnd', 'msgrcv', 'nsignals', 'nvcsw', 'nivcsw')]


def timeval_ns(value):
    sec, usec = value.seconds, value.microseconds
    if sec < 0 or not 0 <= usec < 1_000_000 or sec > (I64_MAX - usec * 1000) // 1_000_000_000:
        raise ValueError('accounting_counter_overflow')
    return sec * 1_000_000_000 + usec * 1000


def self_cpu_ns():
    if (sys.platform != 'linux' or platform.machine() != 'x86_64' or ctypes.sizeof(ctypes.c_long) != 8
            or ctypes.sizeof(Rusage) != 144):
        raise ValueError('accounting_admission_closed')
    libc = ctypes.CDLL(None, use_errno=True)
    read = libc.getrusage
    read.argtypes, read.restype = [ctypes.c_int, ctypes.POINTER(Rusage)], ctypes.c_int
    usage = Rusage()
    if read(0, ctypes.byref(usage)) != 0:  # Linux RUSAGE_SELF, excludes children
        raise ValueError('accounting_counter_invalid')
    user, system = timeval_ns(usage.user), timeval_ns(usage.system)
    if user > I64_MAX - system:
        raise ValueError('accounting_counter_overflow')
    return user + system


def parent_total(controller_ns, worker_ns, ceiling_ns):
    if any(type(v) is not int or not 0 <= v <= I64_MAX for v in (controller_ns, worker_ns, ceiling_ns)):
        raise ValueError('accounting_counter_invalid')
    if controller_ns > I64_MAX - worker_ns:
        raise ValueError('accounting_counter_overflow')
    total = controller_ns + worker_ns
    if total > ceiling_ns:
        raise ValueError('accounting_parent_limit')
    return total
