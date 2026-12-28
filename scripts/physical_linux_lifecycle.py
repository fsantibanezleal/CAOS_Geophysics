"""Private bindings for retained Linux launch and cgroup handles.

The owning controller must verify the deployment context, executable, delegation,
credentials and library before constructing this object. This is not admission.
On an uncertain transition handles remain owned; never discard the object.
"""
from __future__ import annotations

import ctypes as c
import os
from dataclasses import dataclass


class Spec(c.Structure):
    _fields_ = [('device', c.c_uint64), ('inode', c.c_uint64), ('mount_id', c.c_uint64),
                ('controller_uid', c.c_uint32), ('controller_gid', c.c_uint32),
                ('compute_uid', c.c_uint32), ('compute_gid', c.c_uint32),
                ('executable', c.c_char_p), ('argv', c.POINTER(c.c_char_p)), ('argc', c.c_uint32),
                ('stdin_fd', c.c_int), ('stdout_fd', c.c_int), ('stderr_fd', c.c_int)]


class Child(c.Structure):
    _fields_ = [('pid', c.c_int), ('pidfd', c.c_int), ('channel_fd', c.c_int), ('go_sent', c.c_int),
                ('device', c.c_uint64), ('inode', c.c_uint64), ('mount_id', c.c_uint64)]


@dataclass(frozen=True)
class Launch:
    device: int
    inode: int
    mount_id: int
    controller_uid: int
    controller_gid: int
    compute_uid: int
    compute_gid: int
    argv: tuple[bytes, ...]
    stdin_fd: int
    stdout_fd: int
    stderr_fd: int

    def native(self):
        for value in (self.device, self.inode, self.mount_id):
            if type(value) is not int or not 0 <= value < 2**64:
                raise ValueError('accounting_identity_mismatch')
        for value in (self.controller_uid, self.controller_gid, self.compute_uid, self.compute_gid):
            if type(value) is not int or not 0 <= value < 2**32 - 1:
                raise ValueError('accounting_identity_mismatch')
        if (not self.inode or not self.mount_id or not self.compute_uid or not self.compute_gid
                or self.controller_uid == self.compute_uid or self.controller_gid == self.compute_gid):
            raise ValueError('accounting_identity_mismatch')
        if (type(self.argv) is not tuple or not 1 <= len(self.argv) <= 32
                or any(type(a) is not bytes or b'\0' in a or len(a) >= 4096 for a in self.argv)
                or not self.argv[0].startswith(b'/') or sum(len(a) + 1 for a in self.argv) > 16384):
            raise ValueError('accounting_protocol_invalid')
        fds = (self.stdin_fd, self.stdout_fd, self.stderr_fd)
        if any(type(fd) is not int or not 0 <= fd < 2**31 for fd in fds):
            raise ValueError('accounting_protocol_invalid')
        argv = (c.c_char_p * (len(self.argv) + 1))(*self.argv, None)
        spec = Spec(self.device, self.inode, self.mount_id, self.controller_uid, self.controller_gid,
                    self.compute_uid, self.compute_gid, self.argv[0], argv, len(self.argv), *fds)
        return spec, argv  # retain argv storage throughout the native call


class LinuxLifecycle:
    """Own one launch and retained drain handle. No implicit destruction or retry."""

    def __init__(self, library, group_fd, *, clock=None, reap_adopted=None):
        if type(group_fd) is not int or not 3 <= group_fd < 2**31:
            raise ValueError('accounting_identity_mismatch')
        self._library, self.group_fd = library, group_fd
        self.child = Child(-1, -1, -1, 0, 0, 0, 0)
        self.group = c.c_void_p()
        self.phase = 'new'
        self.clock, self.reap_adopted = clock, reap_adopted
        self.stopped_ns = self.root_exit_code = None
        self.drain_verified = False
        signatures = {
            'pl_linux_start': [c.c_int, c.POINTER(Spec), c.POINTER(Child)],
            'pl_linux_go': [c.c_int, c.POINTER(Child)],
            'pl_linux_abort_before_go': [c.POINTER(Child)],
            'pd_linux_bind': [c.c_int, c.POINTER(Child), c.POINTER(c.c_void_p)],
            'pd_linux_populated': [c.c_void_p, c.POINTER(c.c_int)],
            'pd_linux_kill': [c.c_void_p],
            'pd_linux_wait_empty': [c.c_void_p, c.c_uint64],
            'pd_linux_release': [c.POINTER(c.c_void_p)],
        }
        for name, args in signatures.items():
            fn = getattr(library, name)
            fn.argtypes, fn.restype = args, c.c_int

    def start_blocked(self, launch):
        if self.phase != 'new' or type(launch) is not Launch:
            raise ValueError('accounting_transition_invalid')
        spec, _argv = launch.native()
        self.phase = 'held'
        status = self._library.pl_linux_start(self.group_fd, c.byref(spec), c.byref(self.child))
        if status:
            if self.child.pid < 0 and self.child.pidfd < 0:
                self.phase = 'failed'
            raise ValueError('accounting_admission_closed')
        self.phase = 'blocked'

    def bind(self):
        if self.phase != 'blocked':
            raise ValueError('accounting_transition_invalid')
        if self._library.pd_linux_bind(self.group_fd, c.byref(self.child), c.byref(self.group)):
            raise ValueError('accounting_identity_mismatch')
        self.phase = 'bound'

    def go(self):
        if self.phase != 'bound':
            raise ValueError('accounting_transition_invalid')
        if self._library.pl_linux_go(self.group_fd, c.byref(self.child)):
            raise ValueError('accounting_admission_closed')
        self.phase = 'running'

    def abort_before_go(self):
        if self.phase not in ('held', 'blocked', 'bound') or self.child.go_sent:
            raise ValueError('accounting_transition_invalid')
        if self._library.pl_linux_abort_before_go(c.byref(self.child)):
            raise ValueError('accounting_termination_uncertain')
        self.phase = 'aborted_bound' if self.group.value else 'aborted'

    def populated(self):
        if self.phase not in ('bound', 'running', 'empty', 'aborted_bound'):
            raise ValueError('accounting_transition_invalid')
        result = c.c_int(-1)
        if self._library.pd_linux_populated(self.group, c.byref(result)) or result.value not in (0, 1):
            raise ValueError('accounting_termination_uncertain')
        return result.value

    def kill(self):
        if self.phase not in ('running', 'bound', 'empty', 'aborted_bound'):
            raise ValueError('accounting_transition_invalid')
        if self._library.pd_linux_kill(self.group):
            raise ValueError('accounting_termination_uncertain')

    def observe(self):
        """Reap the owned root by pidfd; require an independent adopted-child proof.

        The callback must belong to the exclusive, qualified controller. It must
        establish that all adopted children have been reaped without consuming
        other sessions' children. No default proof is supplied.
        """
        if self.phase not in ('running', 'empty') or not callable(self.reap_adopted):
            raise ValueError('accounting_termination_uncertain')
        if self.root_exit_code is None:
            info = os.waitid(os.P_PIDFD, self.child.pidfd, os.WEXITED | os.WNOHANG)
            if info is not None and info.si_pid:
                if info.si_pid != self.child.pid:
                    raise ValueError('accounting_identity_mismatch')
                if info.si_code == os.CLD_EXITED:
                    self.root_exit_code = info.si_status
                elif info.si_code in (os.CLD_KILLED, os.CLD_DUMPED):
                    self.root_exit_code = -info.si_status
                else:
                    raise ValueError('accounting_termination_uncertain')
        populated = self.populated()
        adopted = self.reap_adopted(populated == 0 and self.root_exit_code is not None)
        if type(adopted) is not bool:
            raise ValueError('accounting_termination_uncertain')
        return dict(populated=populated, root_reaped=self.root_exit_code is not None,
                    adopted_reaped=adopted, root_exit_code=self.root_exit_code)

    def stop(self, reason, at_ns):
        if type(at_ns) is not int or at_ns < 0 or not callable(self.clock):
            raise ValueError('accounting_transition_invalid')
        if self.stopped_ns is None:
            self.stopped_ns = at_ns
        self.kill()

    def drain(self):
        """Verify empty and root/adopted reaping before reporting a drain."""
        if not callable(self.clock):
            raise ValueError('accounting_termination_uncertain')
        self.wait_empty(2_000_000_000)
        state = self.observe()
        if state['populated'] or not state['root_reaped'] or not state['adopted_reaped']:
            raise ValueError('accounting_termination_uncertain')
        drained = self.clock()
        if type(drained) is not int or drained < 0:
            raise ValueError('accounting_counter_invalid')
        self.drain_verified = True
        return self.stopped_ns if self.stopped_ns is not None else drained, drained, self.root_exit_code

    def wait_empty(self, timeout_ns):
        if (self.phase not in ('running', 'bound', 'empty', 'aborted_bound')
                or type(timeout_ns) is not int or not 0 < timeout_ns <= 2_000_000_000):
            raise ValueError('accounting_transition_invalid')
        if self._library.pd_linux_wait_empty(self.group, timeout_ns):
            raise ValueError('accounting_termination_uncertain')
        if self.phase == 'running':
            self.phase = 'empty'

    def release_group(self, *, receipt_durable):
        """Release only after the caller independently seals its receipt.

        Empty alone does not prove reaping or durable publication.
        """
        if (receipt_durable is not True or self.phase not in ('empty', 'aborted_bound')
                or (self.phase == 'empty' and not self.drain_verified)):
            raise ValueError('accounting_release_invalid')
        status = self._library.pd_linux_release(c.byref(self.group))
        # Native close may fail after freeing the object. Never retry a freed pointer.
        if not self.group.value:
            self.phase = 'released' if status == 0 else 'release_uncertain'
        if status or self.group.value:
            raise ValueError('accounting_release_invalid')

    def close_child_handles(self):
        """Close root handles only after release; never retry a failed close."""
        if self.phase not in ('released', 'release_uncertain') or self.root_exit_code is None:
            raise ValueError('accounting_release_invalid')
        failed = False
        for name in ('channel_fd', 'pidfd'):
            fd = getattr(self.child, name)
            if fd >= 0:
                setattr(self.child, name, -1)
                try:
                    os.close(fd)
                except OSError:
                    failed = True
        if failed:
            raise ValueError('accounting_release_invalid')
