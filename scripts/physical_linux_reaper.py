"""Reap descendants in an exclusively owned Linux subreaper controller.

The owner establishes subreaper status and exclusivity before launch. This
helper must never be used in a shared web server or process with other jobs.
"""
import ctypes as c
import os
import sys


class ExclusiveSubreaper:
    def __init__(self):
        if sys.platform != 'linux' or os.getpid() == 1:
            raise ValueError('accounting_admission_closed')
        self.libc = c.CDLL(None, use_errno=True)
        self.prctl = self.libc.prctl
        self.prctl.argtypes = [c.c_int, c.c_ulong, c.c_ulong, c.c_ulong, c.c_ulong]
        self.prctl.restype = c.c_int
        self.pid = os.getpid()
        self._verify()

    def _verify(self):
        value = c.c_int()
        # PR_GET_CHILD_SUBREAPER. The caller must set and own the policy.
        if (os.getpid() != self.pid or self.prctl(37, c.addressof(value), 0, 0, 0) != 0
                or value.value != 1):
            raise ValueError('accounting_admission_closed')

    def __call__(self, group_empty):
        self._verify()
        if type(group_empty) is not bool:
            raise ValueError('accounting_termination_uncertain')
        if not group_empty:
            return False
        # ECHILD is the only positive proof. A live child or a bounded-reap
        # overflow leaves the controller responsible for the remaining debt.
        for _ in range(1024):
            try:
                info = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG)
            except ChildProcessError:
                return True
            if info is None or not info.si_pid:
                return False
        return False
