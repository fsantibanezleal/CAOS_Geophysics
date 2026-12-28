"""Focused portable controls for the HA-05 profile runner. No host execution."""
import ast
import importlib.util
import hashlib
import io
from pathlib import Path
import stat
from types import SimpleNamespace

import pytest

from app.config import configured_profile_host_admission, configured_profile_candidate

ROOT = Path(__file__).resolve().parents[2]


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/"scripts"/(name+".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


host = load_script("profile_host_admission")
installer = load_script("install_profile_candidate_v1")


@pytest.mark.parametrize("value", ["../x", "short", "x;touch", "A1234567", "x/1234567", "a"*65])
def test_run_id_refuses_noncanonical(value):
    with pytest.raises(ValueError, match="run_id"):
        host.run_id(value)


@pytest.mark.parametrize("value", ["../x", "/etc/passwd", "app//x", "app/.git/config", "app/__pycache__/x"])
def test_source_name_refuses_aliases(value):
    with pytest.raises(ValueError, match="source_name"):
        host.relative(value)


def test_dynamic_and_privileged_worker_boundaries_are_distinct():
    base = Path("/opt/fasl-admission/geophysics/run-12345678")
    account = SimpleNamespace(pw_name="geophysics-host-v1",pw_gid=61900)
    config = {"data_root":"/srv/fasl-data/geophysics-profile-host-run-12345678",
              "custody_root":"/srv/fasl-data/geophysics-profile-host-custody-run-12345678"}
    sandbox = host.command(base,"run-12345678",123)
    worker = host.worker_command(base,"run-12345678",config,account,base/".venv/bin/python",123)
    for setting in ("DynamicUser=yes","NoNewPrivileges=yes","PrivateNetwork=yes","ProtectSystem=strict",
                    "CapabilityBoundingSet=","MemoryMax=2G","MemorySwapMax=0"):
        assert "--property="+setting in sandbox
    assert "--property=User=geophysics-host-v1" in worker
    assert "--property=WorkingDirectory="+str(base/"source") in worker
    assert "--property=NoNewPrivileges=no" in worker and "--property=PrivateNetwork=yes" in worker
    assert "--property=ProtectSystem=strict" in worker
    assert "--property=ReadWritePaths="+" ".join((*config.values(),"/run/fasl-geophysics-profile-launch.lock")) in worker
    assert not any("sudo" in arg or "sh -c" in arg for arg in sandbox + worker)
    assert sandbox[-1] == "sandbox" and worker[-1] == str(base)


def test_host_lane_requires_explicit_selector(monkeypatch):
    monkeypatch.delenv("GEOPHYSICS_PROFILE_LANE",raising=False)
    assert not configured_profile_host_admission()
    monkeypatch.setenv("GEOPHYSICS_PROFILE_LANE","host-admission-v1")
    assert configured_profile_host_admission() and not configured_profile_candidate()
    monkeypatch.setenv("GEOPHYSICS_PROFILE_LANE","host-admission-v2")
    with pytest.raises(ValueError):
        configured_profile_host_admission()


def test_host_rule_is_fixed_and_lane_exclusive():
    path = "/opt/fasl-admission/geophysics/run-12345678/science-source/scripts/profile_linux_supervisor.py"
    rule = installer.render_rule("geophysics-host-v1",path,host_admission=True).decode()
    assert "--host-admission-v1" in rule and "NOSETENV" in rule and "NOPASSWD" in rule
    assert rule.count("\n") == 1 and "/bin/sh" not in rule
    with pytest.raises(ValueError, match="lane"):
        installer.render_rule("geophysics-host-v1",path,host_admission=True,diagnostic_v2=True)
    with pytest.raises(ValueError, match="supervisor_path"):
        installer.render_rule("geophysics-host-v1","/tmp/anything.py",host_admission=True)


def test_host_supervisor_dispatch_uses_separate_lane(monkeypatch):
    from uuid import uuid4
    supervisor = load_script("profile_linux_supervisor")
    calls = []
    identifier = str(uuid4())
    monkeypatch.setattr(supervisor,"os",SimpleNamespace(name="posix",geteuid=lambda:0,environ={}))
    monkeypatch.setattr(supervisor,"installation",lambda **kw:(calls.append(kw) or ({},SimpleNamespace(uuid=lambda x:x))))
    monkeypatch.setattr(supervisor,"execute",lambda config,mod,job:calls.append(job) or 0)
    monkeypatch.setattr(supervisor,"sys",SimpleNamespace(argv=["supervisor","--host-admission-v1",identifier]))
    assert supervisor.main() == 0
    assert calls == [dict(candidate=False,diagnostic=False,diagnostic_v2=False,host_admission=True),identifier]


def test_runner_and_driver_parse_without_execution():
    for name in ("scripts/profile_host_admission.py","scripts/profile_host_admission_driver.py",
                 "scripts/profile_linux_supervisor.py","app/profile_linux_worker.py"):
        ast.parse((ROOT/name).read_text(encoding="utf-8"))


def test_source_inventory_rejects_changed_missing_and_extra_files(tmp_path, monkeypatch):
    files = {}
    for name in host.REQUIRED:
        path = tmp_path/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(name.encode())
        files[name] = hashlib.sha256(name.encode()).hexdigest()
    original = Path.lstat
    def root_owned(path):
        info = original(path)
        return SimpleNamespace(st_uid=0,st_mode=stat.S_IFMT(info.st_mode) | 0o555)
    monkeypatch.setattr(Path,"lstat",root_owned)
    monkeypatch.setattr(host,"sealed",lambda path,cap:path.read_bytes())
    host.verify_source(tmp_path,files)
    target = tmp_path/next(iter(files))
    target.write_bytes(b"changed")
    with pytest.raises(ValueError,match="source_hash"):
        host.verify_source(tmp_path,files)
    target.unlink()
    with pytest.raises(ValueError,match="source_incomplete"):
        host.verify_source(tmp_path,files)
    target.write_bytes(target.relative_to(tmp_path).as_posix().encode())
    (tmp_path/"unexpected").write_bytes(b"x")
    with pytest.raises(ValueError,match="source_hash"):
        host.verify_source(tmp_path,files)


def test_sandbox_uses_one_fixed_request_and_bounds_response(monkeypatch, capsys):
    monkeypatch.setattr(host,"controls",lambda:{"verified":True})
    monkeypatch.setattr(host.sys,"stdin",io.TextIOWrapper(io.BytesIO(b'{"mode":"binding-only"}\n')))
    host.sandbox()
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == host.REQUEST.decode().strip()
    assert '"binding-only"' in lines[1]
    monkeypatch.setattr(host.sys,"stdin",io.TextIOWrapper(io.BytesIO(b"x"*65537)))
    with pytest.raises(ValueError,match="controller_response"):
        host.sandbox()
