"""Unprivileged source tests. No cgroup creation, launch or host qualification."""

import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class Counter(ctypes.Structure):
    _fields_ = [
        ("usage_usec", ctypes.c_uint64),
        ("user_usec", ctypes.c_uint64),
        ("system_usec", ctypes.c_uint64),
        ("cpu_ns", ctypes.c_int64),
    ]


def stat(usage, user, system):
    return f"usage_usec {usage}\nuser_usec {user}\nsystem_usec {system}\n".encode()


@unittest.skipUnless(sys.platform == "linux" and shutil.which("cc"), "Linux C compiler required")
class LinuxNativeAccountingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(
            prefix="pa-linux-", dir=os.environ.get("CAOS_NATIVE_TEST_TMPDIR")
        )
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(__file__).resolve().parents[2]
        source = root / "scripts/native/physical_accounting_linux.c"
        library = Path(cls.tmp.name) / "accounting.so"
        subprocess.run(
            [shutil.which("cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
             "-fPIC", "-shared", str(source), "-o", str(library)],
            check=True, capture_output=True,
        )
        cls.lib = ctypes.CDLL(str(library))
        cls.lib.pa_linux_parse.argtypes = [
            ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.POINTER(Counter)
        ]
        cls.lib.pa_linux_parse.restype = ctypes.c_int
        cls.lib.pa_linux_read.argtypes = [
            ctypes.c_int, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_int,
            ctypes.POINTER(Counter),
        ]
        cls.lib.pa_linux_read.restype = ctypes.c_int
        cls.lib.pa_linux_order.argtypes = [ctypes.POINTER(Counter), ctypes.POINTER(Counter)]
        cls.lib.pa_linux_order.restype = ctypes.c_int

    def parse(self, raw, registry=0):
        result = Counter(91, 92, 93, 94)
        status = self.lib.pa_linux_parse(raw, len(raw), registry, ctypes.byref(result))
        return status, result

    def test_charge_uses_larger_native_total_without_erasing_skew(self):
        for raw, expected in ((stat(10, 6, 3), 10000), (stat(8, 6, 3), 9000),
                              (stat(0, 0, 0), 0)):
            with self.subTest(raw=raw):
                status, c = self.parse(raw)
                self.assertEqual(status, 0)
                self.assertEqual(c.cpu_ns, expected)
        _, c = self.parse(stat(8, 6, 3))
        self.assertEqual((c.usage_usec, c.user_usec, c.system_usec), (8, 6, 3))

    def test_exact_registry_and_order_independence(self):
        base = stat(9, 5, 4)
        cfs = b"nr_periods 5\nnr_throttled 1\nthrottled_usec 2\n"
        burst = b"nr_bursts 0\nburst_usec 0\n"
        for raw, registry in ((base, 0), (cfs + base, 1), (base + cfs + burst, 2)):
            self.assertEqual(self.parse(raw, registry)[0], 0)
        for raw, registry in ((base + cfs, 0), (base, 1), (base + cfs, 2),
                              (base + cfs + burst, 1), (base, 3)):
            self.assertEqual(self.parse(raw, registry)[0], 1)

    def test_malformed_and_bounded_inputs_leave_output_untouched(self):
        bad = [b"", b"x" * 4097, stat(1, 2, 3) + b"usage_usec 1\n",
               b"usage_usec 1\nuser_usec 2\n", stat(1, 2, 3)[:-1],
               stat("+1", 2, 3), stat("-1", 2, 3), stat("01", 2, 3),
               stat("1 ", 2, 3), stat("1\r", 2, 3), stat("1.0", 2, 3),
               stat(1, 2, 3) + b"unknown 0\n", b"a" * 65 + b" 0\n",
               stat(1, 2, 3) + b"\x00"]
        for raw in bad:
            with self.subTest(raw=raw[:60]):
                status, c = self.parse(raw)
                self.assertNotEqual(status, 0)
                self.assertEqual((c.usage_usec, c.user_usec, c.system_usec, c.cpu_ns),
                                 (91, 92, 93, 94))
        self.assertEqual(self.lib.pa_linux_parse(None, 1, 0, None), 1)

    def test_integer_conversion_boundaries(self):
        limit = (2**63 - 1) // 1000
        self.assertEqual(self.parse(stat(limit, 0, 0))[1].cpu_ns, limit * 1000)
        for raw in (stat(limit + 1, 0, 0), stat(0, 2**64 - 1, 1),
                    stat(2**64, 0, 0), stat(0, limit, 1)):
            self.assertEqual(self.parse(raw)[0], 4)

    def test_monotonic_native_components_and_consistent_derived_value(self):
        _, a = self.parse(stat(10, 6, 4))
        _, b = self.parse(stat(11, 7, 4))
        order = lambda x, y: self.lib.pa_linux_order(ctypes.byref(x), ctypes.byref(y))
        self.assertEqual(order(a, b), 0)
        _, c = self.parse(stat(12, 5, 7))
        self.assertEqual(order(a, c), 5)
        b.cpu_ns = 1
        self.assertEqual(order(a, b), 1)

    def test_non_cgroup_and_invalid_fd_refuse_without_reading(self):
        result = Counter(91, 92, 93, 94)
        fd = os.open(self.tmp.name, os.O_RDONLY | os.O_DIRECTORY)
        try:
            st = os.fstat(fd)
            self.assertEqual(self.lib.pa_linux_read(fd, st.st_dev, st.st_ino, 0,
                                                    ctypes.byref(result)), 3)
            self.assertEqual(self.lib.pa_linux_read(-1, 1, 1, 0, ctypes.byref(result)), 1)
            self.assertEqual((result.usage_usec, result.cpu_ns), (91, 94))
        finally:
            os.close(fd)


if __name__ == "__main__":
    unittest.main()
