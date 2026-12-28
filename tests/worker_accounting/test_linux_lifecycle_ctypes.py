"""Link the real Linux primitives and check bridge rejection without a launch."""

import ctypes as ct
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


@unittest.skipUnless(sys.platform == "linux" and platform.machine() == "x86_64"
                     and os.geteuid() != 0 and shutil.which("cc"),
                     "unprivileged Linux x86_64 C compiler required")
class LinuxLifecycleCtypesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(
            prefix="lifecycle-ctypes-", dir=os.environ.get("CAOS_NATIVE_TEST_TMPDIR")
        )
        cls.addClassCleanup(cls.tmp.cleanup)
        lib = Path(cls.tmp.name) / "physical.so"
        sources = [ROOT / "scripts/native" / name for name in (
            "physical_accounting_linux.c", "physical_launch_linux.c", "physical_drain_linux.c"
        )]
        subprocess.run(
            [shutil.which("cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             "-fPIC", "-shared", *map(str, sources), "-o", str(lib)],
            check=True, capture_output=True,
        )
        cls.lib = ct.CDLL(str(lib))

    def test_non_cgroup_context_stays_closed(self):
        from physical_linux_lifecycle import Launch, LinuxLifecycle

        fd = os.open(self.tmp.name, os.O_RDONLY | os.O_DIRECTORY)
        try:
            st = os.fstat(fd)
            lifecycle = LinuxLifecycle(self.lib, fd)
            launch = Launch(
                device=st.st_dev, inode=st.st_ino, mount_id=1,
                controller_uid=os.getuid(), controller_gid=os.getgid(),
                compute_uid=12345 if os.getuid() != 12345 else 12346,
                compute_gid=12345 if os.getgid() != 12345 else 12346,
                argv=(b"/reviewed/interpreter",), stdin_fd=0, stdout_fd=1, stderr_fd=2,
            )
            with self.assertRaisesRegex(ValueError, "accounting_admission_closed"):
                lifecycle.start_blocked(launch)
            self.assertEqual(lifecycle.phase, "failed")
            self.assertEqual((lifecycle.child.pid, lifecycle.child.pidfd,
                              lifecycle.child.channel_fd), (-1, -1, -1))
            self.assertIsNone(lifecycle.group.value)
            with self.assertRaisesRegex(ValueError, "accounting_transition_invalid"):
                lifecycle.go()
            with self.assertRaisesRegex(ValueError, "accounting_transition_invalid"):
                lifecycle.bind()
        finally:
            os.close(fd)

    def test_native_invalid_handles_refuse(self):
        from physical_linux_lifecycle import Child, Spec

        self.lib.pl_linux_start.argtypes = [ct.c_int, ct.POINTER(Spec), ct.POINTER(Child)]
        self.lib.pd_linux_bind.argtypes = [ct.c_int, ct.POINTER(Child), ct.POINTER(ct.c_void_p)]
        self.lib.pd_linux_kill.argtypes = [ct.c_void_p]
        self.lib.pd_linux_wait_empty.argtypes = [ct.c_void_p, ct.c_uint64]
        child = Child(-1, -1, -1, 0, 0, 0, 0)
        group = ct.c_void_p()
        self.assertEqual(self.lib.pl_linux_start(-1, None, ct.byref(child)), 1)
        self.assertEqual(self.lib.pd_linux_bind(-1, ct.byref(child), ct.byref(group)), 1)
        self.assertIsNone(group.value)
        self.assertEqual(self.lib.pd_linux_kill(group), 1)
        self.assertEqual(self.lib.pd_linux_wait_empty(group, 2_000_000_000), 1)


if __name__ == "__main__":
    unittest.main()
