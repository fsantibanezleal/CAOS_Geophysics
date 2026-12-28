import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location(
    "profile_supervisor", Path(__file__).resolve().parents[2] / "scripts/profile_linux_supervisor.py")
supervisor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(supervisor)


def test_scratch_allocation_uses_blocks_and_checks_mount(monkeypatch):
    fs = SimpleNamespace(f_blocks=16384, f_bfree=16380, f_frsize=4096)
    monkeypatch.setattr(supervisor.os, "fstatvfs", lambda fd: fs if fd == 42 else None, raising=False)
    assert supervisor.scratch_allocation(42, 64*1024**2) == 16384
    with pytest.raises(ValueError, match="scratch_mount_changed"):
        supervisor.scratch_allocation(42, 32*1024**2)
    fs.f_bfree = 16385
    with pytest.raises(ValueError, match="scratch_mount_changed"):
        supervisor.scratch_allocation(42, 64*1024**2)
