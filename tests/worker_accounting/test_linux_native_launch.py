"""Compile and exercise pre-clone rejection paths without cgroup privileges."""

import ctypes as ct
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest


class Spec(ct.Structure):
    _fields_ = [
        ("device", ct.c_uint64), ("inode", ct.c_uint64), ("mount_id", ct.c_uint64),
        ("controller_uid", ct.c_uint32), ("controller_gid", ct.c_uint32),
        ("compute_uid", ct.c_uint32), ("compute_gid", ct.c_uint32),
        ("executable", ct.c_char_p), ("argv", ct.POINTER(ct.c_char_p)),
        ("argc", ct.c_uint32), ("stdin_fd", ct.c_int), ("stdout_fd", ct.c_int),
        ("stderr_fd", ct.c_int),
    ]


class Child(ct.Structure):
    _fields_ = [
        ("pid", ct.c_int), ("pidfd", ct.c_int), ("channel_fd", ct.c_int),
        ("go_sent", ct.c_int), ("device", ct.c_uint64), ("inode", ct.c_uint64),
        ("mount_id", ct.c_uint64),
    ]


def empty_child():
    return Child(-1, -1, -1, 0, 0, 0, 0)


@unittest.skipUnless(sys.platform == "linux" and platform.machine() == "x86_64"
                     and shutil.which("cc"), "Linux x86_64 C compiler required")
class LinuxNativeLaunchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(
            prefix="pl-linux-", dir=os.environ.get("CAOS_NATIVE_TEST_TMPDIR")
        )
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(__file__).resolve().parents[2]
        library = Path(cls.tmp.name) / "launch.so"
        subprocess.run(
            [shutil.which("cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC",
             "-shared", str(root / "scripts/native/physical_launch_linux.c"), "-o", str(library)],
            check=True, capture_output=True,
        )
        cls.lib = ct.CDLL(str(library))
        cls.lib.pl_linux_start.argtypes = [ct.c_int, ct.POINTER(Spec), ct.POINTER(Child)]
        cls.lib.pl_linux_go.argtypes = [ct.c_int, ct.POINTER(Child)]
        cls.lib.pl_linux_abort_before_go.argtypes = [ct.POINTER(Child)]
        for fn in (cls.lib.pl_linux_start, cls.lib.pl_linux_go, cls.lib.pl_linux_abort_before_go):
            fn.restype = ct.c_int

    def make_spec(self, st):
        argv = (ct.c_char_p * 2)(b"/reviewed/interpreter", None)
        spec = Spec(st.st_dev, st.st_ino, 1, os.getuid(), os.getgid(),
                    12345 if os.getuid() != 12345 else 12346,
                    12345 if os.getgid() != 12345 else 12346,
                    argv[0], argv, 1, 0, 1, 2)
        return spec, argv

    def test_non_cgroup_and_mismatched_identity_reject_before_clone(self):
        fd = os.open(self.tmp.name, os.O_RDONLY | os.O_DIRECTORY)
        try:
            spec, argv = self.make_spec(os.fstat(fd))
            child = empty_child()
            self.assertEqual(self.lib.pl_linux_start(fd, ct.byref(spec), ct.byref(child)), 2)
            self.assertEqual((child.pid, child.pidfd, child.channel_fd), (-1, -1, -1))
            spec.inode += 1
            self.assertEqual(self.lib.pl_linux_start(fd, ct.byref(spec), ct.byref(child)), 2)
        finally:
            os.close(fd)

    def test_invalid_spec_and_bounded_arguments(self):
        fd = os.open(self.tmp.name, os.O_RDONLY | os.O_DIRECTORY)
        try:
            spec, argv = self.make_spec(os.fstat(fd))
            child = empty_child()
            spec.compute_uid = spec.controller_uid
            self.assertEqual(self.lib.pl_linux_start(fd, ct.byref(spec), ct.byref(child)), 1)
            spec, argv = self.make_spec(os.fstat(fd))
            spec.executable = b"relative"
            self.assertEqual(self.lib.pl_linux_start(fd, ct.byref(spec), ct.byref(child)), 1)
            spec, argv = self.make_spec(os.fstat(fd))
            argv[0] = b"/" + b"x" * 4095
            spec.executable = argv[0]
            self.assertEqual(self.lib.pl_linux_start(fd, ct.byref(spec), ct.byref(child)), 1)
            spec, argv = self.make_spec(os.fstat(fd))
            spec.argc = 33
            self.assertEqual(self.lib.pl_linux_start(fd, ct.byref(spec), ct.byref(child)), 1)
            self.assertEqual((child.pid, child.pidfd, child.channel_fd), (-1, -1, -1))
        finally:
            os.close(fd)

    def test_uninitialized_and_post_go_handles_refuse(self):
        child = empty_child()
        self.assertEqual(self.lib.pl_linux_go(-1, ct.byref(child)), 1)
        self.assertEqual(self.lib.pl_linux_abort_before_go(ct.byref(child)), 1)
        child.go_sent = 1
        self.assertEqual(self.lib.pl_linux_abort_before_go(ct.byref(child)), 1)
        self.assertEqual(self.lib.pl_linux_go(-1, ct.byref(child)), 1)


if __name__ == "__main__":
    unittest.main()
