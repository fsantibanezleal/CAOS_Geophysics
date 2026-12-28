"""The retained manager counter must be final and from the exact unit."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

spec = importlib.util.spec_from_file_location(
    "profile_supervisor", Path(__file__).resolve().parents[2] / "scripts/profile_linux_supervisor.py")
supervisor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(supervisor)


@pytest.mark.parametrize("state,usage,result,valid", [
    ("exited","123456","success",True), ("running","123456","success",False),
    ("exited","[not set]","success",False), ("exited","0","success",False),
    ("exited","123456","exit-code",False), ("exited","-1","success",False),
    ("failed","123456","oom-kill",True), ("failed","123456","success",False),
    ("failed","[not set]","oom-kill",False),
])
def test_final_counter_requires_successful_exited_unit(monkeypatch,state,usage,result,valid):
    unit = "geophysics-profile-"+str(uuid4())+".service"
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(stdout=f"MainPID=0\nSubState={state}\nResult={result}\nCPUUsageNSec={usage}\n".encode())
    monkeypatch.setattr(supervisor.subprocess,"run",run)
    if valid:
        counter = supervisor.final_unit_cpu(unit)
        assert counter["unit"] == unit and counter["usage_ns"] == int(usage) and counter["final"] is True
        assert calls[0][2] == unit and "--property=CPUUsageNSec" in calls[0]
    else:
        with pytest.raises(ValueError):
            supervisor.final_unit_cpu(unit)


def test_counter_refuses_unrelated_unit_without_query(monkeypatch):
    def unexpected(*args,**kwargs):
        pytest.fail("unrelated unit queried")
    monkeypatch.setattr(supervisor.subprocess,"run",unexpected)
    with pytest.raises(ValueError):
        supervisor.final_unit_cpu("ssh.service")
