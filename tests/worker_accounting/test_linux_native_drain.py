"""Unprivileged source tests. No cgroup writes, process launch or host admission."""

import ctypes as ct
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest


class Child(ct.Structure):
    _fields_ = [
        ("pid", ct.c_int), ("pidfd", ct.c_int), ("channel_fd", ct.c_int),
        ("go_sent", ct.c_int), ("device", ct.c_uint64), ("inode", ct.c_uint64),
        ("mount_id", ct.c_uint64),
    ]


@unittest.skipUnless(sys.platform == "linux" and platform.machine() == "x86_64"
                     and shutil.which("cc"), "Linux x86_64 C compiler required")
class LinuxNativeDrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(
            prefix="pd-linux-", dir=os.environ.get("CAOS_NATIVE_TEST_TMPDIR")
        )
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(__file__).resolve().parents[2]
        library = Path(cls.tmp.name) / "drain.so"
        subprocess.run(
            [shutil.which("cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             "-fPIC", "-shared", str(root / "scripts/native/physical_drain_linux.c"),
             "-o", str(library)],
            check=True, capture_output=True,
        )
        cls.lib = ct.CDLL(str(library))
        cls.lib.pd_linux_parse_events.argtypes = [ct.c_void_p, ct.c_size_t, ct.POINTER(ct.c_int)]
        cls.lib.pd_linux_bind.argtypes = [ct.c_int, ct.POINTER(Child), ct.POINTER(ct.c_void_p)]
        cls.lib.pd_linux_populated.argtypes = [ct.c_void_p, ct.POINTER(ct.c_int)]
        cls.lib.pd_linux_kill.argtypes = [ct.c_void_p]
        cls.lib.pd_linux_wait_empty.argtypes = [ct.c_void_p, ct.c_uint64]
        cls.lib.pd_linux_release.argtypes = [ct.POINTER(ct.c_void_p)]

    def test_events_variants(self):
        for raw, expected in ((b"populated 0\n", 0), (b"populated 1\nfrozen 0\n", 1),
                              (b"frozen 1\npopulated 0\n", 0)):
            with self.subTest(raw=raw):
                result = ct.c_int(-1)
                self.assertEqual(self.lib.pd_linux_parse_events(raw, len(raw), ct.byref(result)), 0)
                self.assertEqual(result.value, expected)

    def test_invalid_events_do_not_change_output(self):
        for raw in (b"", b"frozen 0\n", b"populated 2\n", b"populated 00\n",
                    b"populated 1", b"populated -1\n", b"populated 0\r\n",
                    b"populated 0\npopulated 1\n", b"populated 0\nunknown 0\n",
                    b"populated 0\nfrozen 1\nfrozen 0\n", b"x" * 4097):
            with self.subTest(raw=raw[:40]):
                result = ct.c_int(77)
                self.assertEqual(self.lib.pd_linux_parse_events(raw, len(raw), ct.byref(result)), 1)
                self.assertEqual(result.value, 77)
        self.assertEqual(self.lib.pd_linux_parse_events(None, 1, None), 1)

    def test_non_cgroup_cannot_be_bound_or_killed(self):
        fd = os.open(self.tmp.name, os.O_RDONLY | os.O_DIRECTORY)
        try:
            st = os.fstat(fd)
            child = Child(os.getpid(), fd, fd, 0, st.st_dev, st.st_ino, 1)
            group = ct.c_void_p()
            self.assertEqual(self.lib.pd_linux_bind(fd, ct.byref(child), ct.byref(group)), 2)
            self.assertIsNone(group.value)
            self.assertEqual(self.lib.pd_linux_kill(group), 1)
            self.assertEqual(self.lib.pd_linux_release(ct.byref(group)), 1)
        finally:
            os.close(fd)

    def test_null_handles_and_invalid_timeouts(self):
        result = ct.c_int(77)
        self.assertEqual(self.lib.pd_linux_populated(None, ct.byref(result)), 1)
        self.assertEqual(result.value, 77)
        self.assertEqual(self.lib.pd_linux_wait_empty(None, 0), 1)
        self.assertEqual(self.lib.pd_linux_wait_empty(None, 2_000_000_001), 1)
        self.assertEqual(self.lib.pd_linux_bind(-1, None, None), 1)


if __name__ == "__main__":
    unittest.main()
