"""Build/ABI and invalid-context checks only. Never provision or launch a child."""

import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "physical_linux_build", ROOT / "scripts/build_physical_linux_native.py")
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)


class LaunchSpec(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in ("device", "inode", "mount_id")] + [
        (name, ctypes.c_uint32) for name in ("controller_uid", "controller_gid", "compute_uid", "compute_gid")
    ] + [("executable", ctypes.c_char_p), ("argv", ctypes.POINTER(ctypes.c_char_p)),
         ("argc", ctypes.c_uint32), ("stdin_fd", ctypes.c_int),
         ("stdout_fd", ctypes.c_int), ("stderr_fd", ctypes.c_int)]


class Child(ctypes.Structure):
    _fields_ = [(name, ctypes.c_int) for name in ("pid", "pidfd", "channel_fd", "go_sent")] + [
        (name, ctypes.c_uint64) for name in ("device", "inode", "mount_id")]


class Counter(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in ("usage_usec", "user_usec", "system_usec")] + [
        ("cpu_ns", ctypes.c_int64)]


@unittest.skipUnless(sys.platform == "linux" and platform.machine() == "x86_64"
                     and shutil.which("/usr/bin/cc"), "Linux x64 and existing cc required")
class LinuxControllerBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("CAOS_NATIVE_TEST_TMPDIR", "/mnt/e/_Temp"))
        if not base.is_dir():
            raise unittest.SkipTest("Existing session temporary directory required")
        cls.tmp = tempfile.TemporaryDirectory(prefix="pa-controller-", dir=base)
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.out = Path(cls.tmp.name) / "build"
        build.build(cls.out)
        cls.report = json.loads((cls.out / "build.json").read_bytes())
        cls.lib = ctypes.CDLL(str(cls.out / "libphysical_linux.so"))

    def test_pinned_abi_and_artifact(self):
        self.assertEqual(self.report["source_pin"], build.SOURCE_PIN)
        self.assertEqual(self.report["abi"], build.expected_abi())
        self.assertEqual(self.report["runtime_admission"], "CLOSED")
        self.assertEqual(self.report["library_sha256"],
                         hashlib.sha256((self.out / "libphysical_linux.so").read_bytes()).hexdigest())
        self.assertEqual(ctypes.sizeof(LaunchSpec), 72)
        self.assertEqual(ctypes.sizeof(Child), 40)
        with self.assertRaises(FileExistsError):
            build.build(self.out)

    def test_source_and_probe_tampering_rejected(self):
        folder = Path(self.tmp.name) / "sources"
        folder.mkdir()
        for name, data in build.verify_sources(build.NATIVE).items():
            (folder / name).write_bytes(data)
        name = "physical_launch_linux.c"
        (folder / name).write_bytes((folder / name).read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "source pin mismatch"):
            build.verify_sources(folder)
        for bad in (b"sizeof.pointer=8\n", b"sizeof.pointer=8\nsizeof.pointer=8\n"):
            with self.assertRaises(ValueError):
                build.parse_probe(bad)

    def test_invalid_context_never_launches(self):
        args = (ctypes.c_char_p * 2)(b"/not-a-program", None)
        spec = LaunchSpec(1, 1, 1, os.getuid(), os.getgid(), os.getuid() + 1,
                          os.getgid() + 1, b"/not-a-program", args, 1, 0, 1, 2)
        child = Child(-1, -1, -1, 0, 0, 0, 0)
        self.lib.pl_linux_start.argtypes = [ctypes.c_int, ctypes.POINTER(LaunchSpec), ctypes.POINTER(Child)]
        # The invalid FD fails identity validation before clone3 or credential changes.
        self.assertEqual(self.lib.pl_linux_start(-1, ctypes.byref(spec), ctypes.byref(child)), 2)
        self.assertEqual((child.pid, child.pidfd, child.channel_fd), (-1, -1, -1))
        self.lib.pa_linux_read.argtypes = [ctypes.c_int, ctypes.c_uint64, ctypes.c_uint64,
                                            ctypes.c_int, ctypes.POINTER(Counter)]
        counter = Counter(1, 2, 3, 4)
        self.assertEqual(self.lib.pa_linux_read(-1, 1, 1, 0, ctypes.byref(counter)), 1)
        self.assertEqual(counter.cpu_ns, 4)
        self.lib.pd_linux_bind.argtypes = [ctypes.c_int, ctypes.POINTER(Child),
                                          ctypes.POINTER(ctypes.c_void_p)]
        group = ctypes.c_void_p()
        self.assertEqual(self.lib.pd_linux_bind(-1, ctypes.byref(child), ctypes.byref(group)), 1)
        self.assertIsNone(group.value)


if __name__ == "__main__":
    unittest.main()
