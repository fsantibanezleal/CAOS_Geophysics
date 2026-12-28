"""Candidate authority is separate from the installed profile lane."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import re
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.config import configured_profile_candidate
from app.profile_linux_exec import LaunchError, SOURCE_FILES, validate_candidate_isolation


def configuration(label, uid):
    return dict(schema="geophysics.profile-linux-config/v3",source_root=f"/opt/{label}/source",
        data_root=f"/srv/{label}/data",custody_root=f"/srv/{label}/custody",python="/opt/runtime/bin/python",
        python_sha256="a"*64,environment_root="/opt/runtime",environment_sha256="b"*64,
        import_closure="/opt/runtime/closure.json",import_closure_sha256="c"*64,
        systemd_library="/usr/lib/x86_64-linux-gnu/libsystemd.so.0",systemd_library_sha256="d"*64,
        uid=uid,gid=uid,source_hashes={name:"e"*64 for name in SOURCE_FILES})


def test_candidate_can_share_only_immutable_runtime():
    active, candidate = configuration("active",61901),configuration("candidate",61902)
    validate_candidate_isolation(candidate,active)
    for key in ("source_root","data_root","custody_root","environment_root"):
        changed = deepcopy(candidate)
        changed["data_root"] = active[key]+"/nested"
        with pytest.raises(LaunchError,match="candidate_path_overlap|configuration_overlap|custody_boundary|environment_boundary"):
            validate_candidate_isolation(changed,active)
    for key in ("uid","gid"):
        changed = dict(candidate,**{key:active[key]})
        with pytest.raises(LaunchError,match="candidate_identity_overlap"):
            validate_candidate_isolation(changed,active)


def test_lane_selection_is_closed(monkeypatch):
    monkeypatch.delenv("GEOPHYSICS_PROFILE_LANE",raising=False)
    assert not configured_profile_candidate()
    monkeypatch.setenv("GEOPHYSICS_PROFILE_LANE","candidate-v1")
    assert configured_profile_candidate()
    monkeypatch.setenv("GEOPHYSICS_PROFILE_LANE","/tmp/config")
    with pytest.raises(ValueError):
        configured_profile_candidate()


def test_supervisor_candidate_mode_cannot_recover_or_select_a_path(monkeypatch):
    script = Path(__file__).resolve().parents[2]/"scripts/profile_linux_supervisor.py"
    spec = importlib.util.spec_from_file_location("candidate_supervisor_test",script)
    supervisor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(supervisor)
    calls = []
    identifier = str(uuid4())
    module = SimpleNamespace(uuid=lambda value:value)
    monkeypatch.setattr(supervisor,"os",SimpleNamespace(name="posix",geteuid=lambda:0,environ={}))
    monkeypatch.setattr(supervisor,"installation",lambda **kw:(calls.append(kw) or ({},module)))
    monkeypatch.setattr(supervisor,"execute",lambda config,mod,job:calls.append(job) or 0)
    monkeypatch.setattr(supervisor,"sys",SimpleNamespace(argv=["supervisor","--candidate-v1",identifier]))
    assert supervisor.main() == 0
    assert calls == [{"candidate":True,"diagnostic":False,"diagnostic_v2":False},identifier]
    monkeypatch.setattr(supervisor,"sys",SimpleNamespace(argv=["supervisor","--diagnostic-v1",identifier]))
    assert supervisor.main() == 0
    assert calls[-2:] == [{"candidate":False,"diagnostic":True,"diagnostic_v2":False},identifier]
    monkeypatch.setattr(supervisor,"sys",SimpleNamespace(argv=["supervisor","--diagnostic-v2",identifier]))
    assert supervisor.main() == 0
    assert calls[-2:] == [{"candidate":False,"diagnostic":False,"diagnostic_v2":True},identifier]
    monkeypatch.setattr(supervisor,"sys",SimpleNamespace(argv=["supervisor","--candidate-v1","--recover",identifier]))
    with pytest.raises(ValueError,match="supervisor_authority"):
        supervisor.main()


def test_installer_rule_only_matches_exact_candidate_invocation():
    script = Path(__file__).resolve().parents[2]/"scripts/install_profile_candidate_v1.py"
    spec = importlib.util.spec_from_file_location("candidate_installer_test",script)
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    path = "/opt/fasl-admission/candidate/source/scripts/profile_linux_supervisor.py"
    rule = installer.render_rule("geophysics-candidate",path).decode()
    pattern = rule.split("/usr/bin/python3 ",1)[1].strip()
    identifier = str(uuid4())
    assert re.fullmatch(pattern,f"-I -B {path} --candidate-v1 {identifier}")
    for extra in (" --recover", " --candidate-v1", "\nother"):
        assert not re.fullmatch(pattern,f"-I -B {path} --candidate-v1 {identifier}{extra}")
    assert not re.fullmatch(pattern,f"-I -B {path} --recover {identifier}")
    diagnostic = installer.render_rule("geophysics-diagnostic",path,diagnostic=True).decode().split("/usr/bin/python3 ",1)[1].strip()
    assert re.fullmatch(diagnostic,f"-I -B {path} --diagnostic-v1 {identifier}")
    assert not re.fullmatch(diagnostic,f"-I -B {path} --candidate-v1 {identifier}")
    v2 = installer.render_rule("geophysics-diagnostic",path,diagnostic_v2=True).decode().split("/usr/bin/python3 ",1)[1].strip()
    assert re.fullmatch(v2,f"-I -B {path} --diagnostic-v2 {identifier}")
    assert not re.fullmatch(v2,f"-I -B {path} --diagnostic-v1 {identifier}")
    for user,script_path in (("root",path),("user ALL",path),("user",path+" *"),("user","/tmp/evil.py")):
        with pytest.raises(ValueError):
            installer.render_rule(user,script_path)


@pytest.mark.parametrize("phase,error,expected",[
    ("custody_persist",ValueError("recovery_member_owner"),"prelaunch_custody_persist_recovery_member_owner"),
    ("guardian_start",ValueError("manager_library_changed"),"prelaunch_guardian_start_manager_library_changed"),
    ("input_copy",ValueError("private /tmp/secret"),"prelaunch_input_copy_invalid_value"),
    ("unit_check",OSError("private /srv/secret"),"prelaunch_unit_check_os_error"),
    ("private path",RuntimeError("secret"),"prelaunch_unknown_phase_unexpected_error"),
    ("stage_check",ValueError("unknown_host_stage", "secret"),"prelaunch_stage_check_invalid_value"),
])
def test_prelaunch_diagnostic_is_closed(phase,error,expected):
    script = Path(__file__).resolve().parents[2]/"scripts/profile_linux_supervisor.py"
    spec = importlib.util.spec_from_file_location("diagnostic_supervisor_test",script)
    supervisor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(supervisor)
    assert supervisor.prelaunch_failure(phase,error) == expected
