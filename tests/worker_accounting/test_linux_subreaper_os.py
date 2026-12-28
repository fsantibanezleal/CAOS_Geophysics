"""Exercise the exclusive reaper in a disposable unprivileged Linux process."""

import ctypes as ct
import os
from pathlib import Path
import select
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def ready(fd):
    poller = select.poll()
    poller.register(fd, select.POLLIN)
    if not poller.poll(3000):
        raise AssertionError("child did not become ready")


def read_line(fd):
    data = bytearray()
    while len(data) < 64:
        ready(fd)
        part = os.read(fd, 1)
        if not part:
            raise AssertionError("unexpected pipe EOF")
        data.extend(part)
        if part == b"\n":
            return bytes(data)
    raise AssertionError("oversized message")


def exercise_subreaper():
    from physical_linux_reaper import ExclusiveSubreaper

    if os.geteuid() == 0:
        raise AssertionError("run this fixture as an unprivileged user")
    libc = ct.CDLL(None, use_errno=True)
    prctl = libc.prctl
    prctl.argtypes = [ct.c_int, ct.c_ulong, ct.c_ulong, ct.c_ulong, ct.c_ulong]
    prctl.restype = ct.c_int
    if prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER, this process only
        raise AssertionError("cannot establish fixture subreaper")
    reaper = ExclusiveSubreaper()
    gate_r, gate_w = os.pipe()
    report_r, report_w = os.pipe()
    rootfd = grandfd = -1
    try:
        root = os.fork()
        if root == 0:
            try:
                os.close(gate_w)
                os.close(report_r)
                grand = os.fork()
                if grand:
                    os._exit(17)
                os.write(report_w, f"{os.getpid()}\n".encode())
                if os.read(gate_r, 1) != b"P":
                    os._exit(110)
                os.write(report_w, f"{os.getppid()}\n".encode())
                os._exit(23 if os.read(gate_r, 1) == b"X" else 111)
            except BaseException:
                os._exit(112)
        os.close(gate_r)
        gate_r = -1
        os.close(report_w)
        report_w = -1
        rootfd = os.pidfd_open(root)
        grand = int(read_line(report_r))
        grandfd = os.pidfd_open(grand)
        ready(rootfd)
        info = os.waitid(os.P_PIDFD, rootfd, os.WEXITED | os.WNOHANG)
        assert info.si_pid == root and info.si_code == os.CLD_EXITED and info.si_status == 17
        os.write(gate_w, b"P")
        assert int(read_line(report_r)) == os.getpid()
        assert reaper(False) is False
        assert reaper(True) is False  # An adopted live child remains.
        os.write(gate_w, b"X")
        ready(grandfd)
        info = os.waitid(os.P_PIDFD, grandfd, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        assert info.si_pid == grand and info.si_status == 23
        assert reaper(True) is True
        assert reaper(True) is True
    finally:
        # EOF also releases the fixture if an assertion failed.
        for fd in (gate_r, gate_w, report_r, report_w, rootfd, grandfd):
            if fd >= 0:
                os.close(fd)


@unittest.skipUnless(sys.platform == "linux" and hasattr(os, "pidfd_open")
                     and os.geteuid() != 0, "unprivileged Linux with pidfd required")
class LinuxSubreaperOSTests(unittest.TestCase):
    def test_adoption_and_reaping_in_isolated_process(self):
        completed = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--fixture"],
            capture_output=True, timeout=12, text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture"]:
        exercise_subreaper()
    else:
        unittest.main()
