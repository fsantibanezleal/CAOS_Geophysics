import ctypes
import platform
import sys

import pytest

from scripts.physical_linux_parent_cpu import Timeval, parent_total, self_cpu_ns, timeval_ns


def test_timeval_and_checked_parent_sum():
    assert timeval_ns(Timeval(3, 123456)) == 3_123_456_000
    assert parent_total(3, 7, 10) == 10
    for args in ((3, 8, 10), (True, 1, 10), (2**63 - 1, 1, 2**63 - 1)):
        with pytest.raises(ValueError):
            parent_total(*args)
    with pytest.raises(ValueError):
        timeval_ns(Timeval(0, 1_000_000))


@pytest.mark.skipif(sys.platform != 'linux' or platform.machine() != 'x86_64' or ctypes.sizeof(ctypes.c_long) != 8,
                    reason='Linux x86-64 ABI only')
def test_actual_self_cpu_is_nondecreasing():
    first = self_cpu_ns()
    assert self_cpu_ns() >= first >= 0
