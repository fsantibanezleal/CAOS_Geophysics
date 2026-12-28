import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location(
    "scratch_observer", Path(__file__).resolve().parents[2] / "scripts/observe_profile_host_scratch.py")
observer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(observer)


def test_allocated_uses_tmpfs_blocks_and_refuses_wrong_mount():
    fs = SimpleNamespace(f_blocks=16384, f_bfree=16380, f_frsize=4096)
    assert observer.allocated(fs) == 16384
    fs.f_blocks = 100
    with pytest.raises(ValueError):
        observer.allocated(fs)


def test_sample_checks_identity_on_both_sides(monkeypatch):
    expected = Path("/expected")
    links = iter((str(expected), "/changed"))
    monkeypatch.setattr(observer.os, "readlink", lambda _: next(links))
    monkeypatch.setattr(observer.os, "statvfs", lambda _: SimpleNamespace(
        f_blocks=16384, f_bfree=16380, f_frsize=4096), raising=False)
    assert observer.sample("123", expected) is None


def test_job_ids_are_canonical():
    assert observer.valid_job("a44769aa-db4d-4e42-8bf0-1e912f927842")
    assert not observer.valid_job("../../other")
    assert not observer.valid_job("A44769AA-DB4D-4E42-8BF0-1E912F927842")
