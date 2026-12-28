import importlib.util
from pathlib import Path

import pytest

from app.profile_linux_worker import recovery_command


def load(name):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).resolve().parents[2]/"scripts"/(name+".py"))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


installer=load("install_profile_candidate_v1")
supervisor=load("profile_linux_supervisor")


def test_control_rule_is_exact_and_cannot_select_a_path():
    rule=installer.render_rule("geophysics-control-v1","/opt/fasl-admission/geophysics/control-12345678/science-source/scripts/profile_linux_supervisor.py",host_control=True).decode()
    assert len(rule.splitlines())==3
    for flag in ("--host-control-v1","--host-control-recover-v1","--host-control-recover-incomplete-v1"):
        assert " "+flag+" [0-9a-f]" in rule
    assert "SETENV:" in rule and "NOSETENV:" in rule
    with pytest.raises(ValueError):
        installer.render_rule("geophysics-control-v1","/opt/x/scripts/profile_linux_supervisor.py",host_control=True,host_admission=True)


def test_control_paths_are_separate_from_host_admission():
    cfg=dict(source_root="/opt/fasl-admission/geophysics/control-12345678/science-source",
             data_root="/srv/fasl-data/geophysics-profile-control-control-12345678",
             custody_root="/srv/fasl-data/geophysics-profile-control-custody-control-12345678")
    installer.validate_control_paths(cfg)
    cfg["data_root"]="/srv/fasl-data/geophysics-profile-host-ha05-b0f6cf91-r3"
    with pytest.raises(ValueError):
        installer.validate_control_paths(cfg)


def test_recovery_never_falls_back_to_production_for_control():
    cmd=["sudo","-n","python","-I","-B","/opt/control/supervisor.py","--host-control-v1","job"]
    assert recovery_command(cmd)[-2:]==["--host-control-recover-v1","job"]
    assert recovery_command(cmd,incomplete=True)[-2:]==["--host-control-recover-incomplete-v1","job"]
    old=[*cmd[:-2],"--host-admission-v1","job"]
    assert recovery_command(old)[-2:]==["--recover","job"]


def test_control_and_other_authority_cannot_be_combined():
    with pytest.raises(ValueError,match="supervisor_authority"):
        supervisor.installation(host_admission=True,host_control=True)
