from types import SimpleNamespace

import pytest

import scripts.physical_linux_reaper as module


def test_reaper_requires_exclusive_subreaper_state(monkeypatch):
    monkeypatch.setattr(module.sys, 'platform', 'win32')
    with pytest.raises(ValueError, match='accounting_admission_closed'):
        module.ExclusiveSubreaper()


def test_reaper_requires_empty_group_and_echild(monkeypatch):
    reaper = object.__new__(module.ExclusiveSubreaper)
    monkeypatch.setattr(reaper, '_verify', lambda: None)
    assert reaper(False) is False
    with pytest.raises(ValueError):
        reaper(1)
    monkeypatch.setattr(module.os, 'P_ALL', 0, raising=False)
    monkeypatch.setattr(module.os, 'WEXITED', 4, raising=False)
    monkeypatch.setattr(module.os, 'WNOHANG', 1, raising=False)
    monkeypatch.setattr(module.os, 'waitid', lambda *args: None, raising=False)
    assert reaper(True) is False
    calls = iter([SimpleNamespace(si_pid=17), ChildProcessError()])

    def wait(*args):
        item = next(calls)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(module.os, 'waitid', wait)
    assert reaper(True) is True


def test_reaper_does_not_claim_unbounded_drain(monkeypatch):
    reaper = object.__new__(module.ExclusiveSubreaper)
    monkeypatch.setattr(reaper, '_verify', lambda: None)
    monkeypatch.setattr(module.os, 'P_ALL', 0, raising=False)
    monkeypatch.setattr(module.os, 'WEXITED', 4, raising=False)
    monkeypatch.setattr(module.os, 'WNOHANG', 1, raising=False)
    monkeypatch.setattr(module.os, 'waitid', lambda *args: SimpleNamespace(si_pid=17), raising=False)
    assert reaper(True) is False
