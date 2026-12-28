import ctypes as c
from dataclasses import replace
from types import SimpleNamespace

import pytest

from scripts.physical_linux_lifecycle import Child, Launch, LinuxLifecycle, Spec


class Function:
    def __init__(self, call):
        self.call = call

    def __call__(self, *args):
        return self.call(*args)


def fake_library():
    def start(fd, spec, child):
        out = c.cast(child, c.POINTER(Child)).contents
        assert c.cast(spec, c.POINTER(Spec)).contents.argv[0] == b'/worker'
        out.pid, out.pidfd, out.channel_fd = 42, 50, 51
        return 0

    def bind(fd, child, group):
        c.cast(group, c.POINTER(c.c_void_p)).contents.value = 123
        return 0

    def release(group):
        c.cast(group, c.POINTER(c.c_void_p)).contents.value = None
        return 0

    def populated(group, result):
        c.cast(result, c.POINTER(c.c_int)).contents.value = 0
        return 0

    def go(fd, child):
        c.cast(child, c.POINTER(Child)).contents.go_sent = 1
        return 0

    funcs = dict(pl_linux_start=start, pl_linux_go=go, pl_linux_abort_before_go=lambda p: 0,
                 pd_linux_bind=bind, pd_linux_populated=populated, pd_linux_kill=lambda p: 0,
                 pd_linux_wait_empty=lambda p, n: 0, pd_linux_release=release)
    return SimpleNamespace(**{name: Function(fn) for name, fn in funcs.items()})


def launch():
    return Launch(1, 2, 3, 1000, 1000, 1001, 1001, (b'/worker', b'--run'), 3, 4, 5)


@pytest.mark.parametrize('changes', [dict(inode=0), dict(compute_uid=1000),
                                     dict(argv=(b'relative',)), dict(argv=(b'/worker\0',)),
                                     dict(stdout_fd=-1), dict(device=True)])
def test_launch_rejects_ambiguous_native_values(changes):
    with pytest.raises(ValueError):
        replace(launch(), **changes).native()


def test_bound_lifecycle_requires_drain_and_durable_receipt(monkeypatch):
    life = LinuxLifecycle(fake_library(), 8, clock=lambda: 123, reap_adopted=lambda empty: empty)
    with pytest.raises(ValueError):
        life.go()
    life.start_blocked(launch())
    life.bind()
    life.go()
    with pytest.raises(ValueError):
        life.abort_before_go()
    with pytest.raises(ValueError):
        life.release_group(receipt_durable=True)
    life.wait_empty(100)
    with pytest.raises(ValueError):
        life.release_group(receipt_durable=True)
    import scripts.physical_linux_lifecycle as module
    monkeypatch.setattr(module.os, 'waitid', lambda *args: SimpleNamespace(
        si_pid=42, si_code=module.os.CLD_EXITED, si_status=0), raising=False)
    monkeypatch.setattr(module.os, 'P_PIDFD', 3, raising=False)
    monkeypatch.setattr(module.os, 'WEXITED', 4, raising=False)
    monkeypatch.setattr(module.os, 'WNOHANG', 1, raising=False)
    monkeypatch.setattr(module.os, 'CLD_EXITED', 1, raising=False)
    assert life.drain() == (123, 123, 0)
    with pytest.raises(ValueError):
        life.release_group(receipt_durable=False)
    life.release_group(receipt_durable=True)
    assert life.phase == 'released' and not life.group.value
    with pytest.raises(ValueError):
        life.release_group(receipt_durable=True)


def test_failed_native_start_retains_uncertain_handles():
    lib = fake_library()

    def failed(fd, spec, child):
        out = c.cast(child, c.POINTER(Child)).contents
        out.pid, out.pidfd = 42, 50
        return 6

    lib.pl_linux_start.call = failed
    life = LinuxLifecycle(lib, 8)
    with pytest.raises(ValueError):
        life.start_blocked(launch())
    assert life.phase == 'held' and life.child.pidfd == 50
    life.abort_before_go()
    assert life.phase == 'aborted'


def test_native_release_failure_cannot_reuse_freed_pointer():
    lib = fake_library()
    release = lib.pd_linux_release.call

    def fail(group):
        release(group)
        return 3

    lib.pd_linux_release.call = fail
    life = LinuxLifecycle(lib, 8)
    life.start_blocked(launch())
    life.bind()
    life.go()
    life.wait_empty(100)
    life.drain_verified = True
    with pytest.raises(ValueError):
        life.release_group(receipt_durable=True)
    assert life.phase == 'release_uncertain' and not life.group.value
