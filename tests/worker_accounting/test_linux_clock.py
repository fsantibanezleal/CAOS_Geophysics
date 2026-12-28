import platform
import sys

import pytest

from scripts.physical_linux_clock import LinuxElapsedClock, Timespec, timespec_ns


def test_timespec_conversion_and_overflow():
    assert timespec_ns(Timespec(2, 123)) == 2_000_000_123
    for value in (Timespec(-1, 0), Timespec(0, -1), Timespec(0, 1_000_000_000), Timespec(2**63-1, 0)):
        with pytest.raises(ValueError):
            timespec_ns(value)


@pytest.mark.skipif(sys.platform != 'linux' or platform.machine() != 'x86_64', reason='Linux x86-64 ABI only')
def test_native_clock_is_elapsed_and_nondecreasing():
    clock = LinuxElapsedClock()
    first = clock()
    assert clock() >= first >= 0
