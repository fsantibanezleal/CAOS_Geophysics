"""Isolated, source-bound host controls. Never runs the 40-job matrix."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import time

BASE = Path(sys.argv[2]) if len(sys.argv) == 4 else None
EXPECTED = sys.argv[3] if len(sys.argv) == 4 else ""
CONFIG = Path("/etc/fasl/geophysics-profile-host-control-v1.json")
INPUT_BASE = Path("/opt/fasl-admission/geophysics/ha05-b0f6cf91-r3/inputs")
INPUT_MANIFEST = Path("/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json")
STAGE = "binding"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value):
    if not value:
        raise ValueError("control_refused")


def bind():
    require(BASE and BASE.is_absolute() and len(EXPECTED) == 64)
    raw = CONFIG.read_bytes()
    require(sha(raw) == EXPECTED)
    config = json.loads(raw)
    require(os.geteuid() == config["uid"] and os.geteuid() != 0 and
            config["source_root"] == str(BASE/"science-source") and
            config["data_root"] == "/srv/fasl-data/geophysics-profile-control-"+BASE.name and
            config["custody_root"] == "/srv/fasl-data/geophysics-profile-control-custody-"+BASE.name)
    return config


def settings_for(config):
    from app.config import Settings
    return Settings(data_dir=Path(config["data_root"]), auth_secret=secrets.token_hex(32),
        public_origin="http://testserver", cookie_secure=False, auth_mode="local",
        profile_online_enabled=True, profile_linux_host_control=True,
        profile_python=Path(config["python"]),
        profile_linux_supervisor=Path(config["source_root"])/"scripts/profile_linux_supervisor.py")


def worker(config):
    from app.worker import run_one
    print(json.dumps({"job_id":asyncio.run(run_one(settings_for(config)))}), flush=True)


def wait_science(config, job, process, timeout=90):
    cwd = str(Path(config["custody_root"])/job/"scratch")
    end = time.monotonic()+timeout
    while time.monotonic() < end and process.poll() is None:
        result = subprocess.run(["/usr/bin/systemctl","show","geophysics-profile-"+job+".service",
                                 "-p","MainPID","--value"],capture_output=True,text=True,timeout=3)
        pid = result.stdout.strip()
        try:
            if pid.isdigit() and int(pid)>0 and os.readlink("/proc/"+pid+"/cwd") == cwd:
                fs = os.statvfs("/proc/"+pid+"/cwd")
                if fs.f_blocks*fs.f_frsize == 64*1024**2:
                    return True
        except OSError:
            pass
        time.sleep(.1)
    return False


def finish(process, timeout=650):
    out, err = process.communicate(timeout=timeout)
    require(process.returncode == 0 and len(out) <= 4096 and len(err) <= 8192)
    return json.loads(out)["job_id"]


async def lower_limit(settings, job, key, value):
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker
    from app.database import make_engine
    from app.models import ProcessingJob
    engine = make_engine(settings)
    try:
        async with async_sessionmaker(engine,expire_on_commit=False)() as session:
            row = (await session.execute(select(ProcessingJob).where(ProcessingJob.id == job))).scalar_one()
            require(row.state == "queued")
            row.preflight = {**row.preflight,key:value}
            await session.commit()
    finally:
        await engine.dispose()


async def mark_interrupted(settings):
    from sqlalchemy.ext.asyncio import async_sessionmaker
    from app.database import make_engine
    from app.worker import _recover_interrupted
    engine = make_engine(settings)
    try:
        await _recover_interrupted(async_sessionmaker(engine,expire_on_commit=False))
    finally:
        await engine.dispose()


def recover(settings, config, job):
    from app.profile_linux_recovery import recover_job
    stage = Path(config["data_root"])/".job-staging"/job
    if stage.exists():
        asyncio.run(recover_job(settings,job))
    require(not stage.exists())


def main(config):
    global STAGE
    from alembic import command
    from alembic.config import Config
    from fastapi.testclient import TestClient
    from app.server import create_app
    from app.bundle import verify_bundle
    from app.processing_contract import canonical_bytes
    from tests.api.conftest import ApiHarness
    from tests.api.test_local_auth import provision, login
    from test_profile_jobs import owned_dataset
    settings = settings_for(config)
    data = settings.data_dir
    require(not (data/"api.sqlite3").exists())
    STAGE = "migration"
    migration = Config(str(BASE/"source/app/alembic.ini"))
    migration.set_main_option("script_location",str(BASE/"source/app/migrations"))
    command.upgrade(migration,"head")
    manifest = json.loads(INPUT_MANIFEST.read_bytes())
    require(sha(INPUT_MANIFEST.read_bytes())=="bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0")
    async def capture(*args):
        raise ValueError("unexpected_message")
    app = create_app(settings,capture)
    rows = []
    def spawn():
        return subprocess.Popen([sys.executable,"-I","-B",str(BASE/"source/scripts/profile_host_controls_driver.py"),
                                 "worker",str(BASE),EXPECTED],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def submit(h, path, dataset, method):
        response = h.request("POST",path,json=dict(dataset_id=dataset["dataset_id"],method_id=method,parameters={}))
        require(response.status_code == 202)
        return response.json()["job_id"]
    with TestClient(app) as client:
        h = ApiHarness(client,app,settings,[])
        provision(h,username="profile-control-owner@example.org")
        require(login(h,username="profile-control-owner@example.org").status_code==204)
        controls = []
        for method,name,sensors,count in (("ert_ohm","slagdump.ohm",38,222),
                                           ("traveltime_sgt","koenigsee.sgt",63,714)):
            STAGE = "nominal"
            raw = (INPUT_BASE/name).read_bytes()
            require(sha(raw)==manifest["inputs"][name])
            project,asset,dataset,meta = owned_dataset(h,raw,method,sensors,count)
            path = "/api/projects/"+project["id"]+"/jobs"
            job = submit(h,path,dataset,meta["method"])
            child = spawn()
            require(finish(child)==job)
            state = client.get(path+"/"+job).json()
            require(state["state"]=="succeeded")
            result = client.get(state["result_url"]).json()
            execution = result["linux_execution"]
            resource = execution["resources"]
            require(result["numerical_verdict"]=="passed" and execution["extinction"]=="proved"
                    and execution["guardian_status"]=="complete" and resource["scratch_samples"]>0
                    and 0<resource["sampled_scratch_peak_bytes"]<.7*64*1024**2)
            bundle = client.get(path+"/"+job+"/export")
            require(bundle.status_code==200 and verify_bundle(bundle.content)[2]==result
                    and client.get(asset["download_url"]).content==raw)
            rows.append(dict(job_id=job,method=meta["method"],sampled_scratch_peak_bytes=resource["sampled_scratch_peak_bytes"],
                             scratch_samples=resource["scratch_samples"],result_sha256=sha(canonical_bytes(result))))
            controls.append((path,dataset,meta["method"],asset,raw))
        path,dataset,method,asset,raw = controls[0]
        STAGE = "cancel"
        job = submit(h,path,dataset,method)
        child = spawn()
        require(wait_science(config,job,child))
        require(h.request("POST",path+"/"+job+"/cancel").status_code==200)
        require(finish(child)==job)
        state=client.get(path+"/"+job).json()
        require(state["state"]=="cancelled" and client.get(path+"/"+job+"/result").status_code==409)
        recover(settings,config,job)
        rows.append(dict(control="cancel",job_id=job,state=state["state"]))
        STAGE = "crash"
        job = submit(h,path,dataset,method)
        child = spawn()
        pidfd = os.pidfd_open(child.pid)
        try:
            require(wait_science(config,job,child) and child.poll() is None)
            signal.pidfd_send_signal(pidfd,signal.SIGKILL)
            child.communicate(timeout=40)
            require(child.returncode==-signal.SIGKILL)
        finally:
            os.close(pidfd)
        receipt=Path(config["custody_root"])/(job+".receipt.json")
        end=time.monotonic()+45
        while not receipt.exists() and time.monotonic()<end:
            time.sleep(.1)
        require(receipt.exists())
        evidence=json.loads(receipt.read_bytes())
        require(evidence["extinction"]=="proved" and evidence["guardian_status"]=="complete")
        asyncio.run(mark_interrupted(settings))
        state=client.get(path+"/"+job).json()
        require(state["state"]=="failed" and state["error"]["code"]=="worker_interrupted"
                and client.get(path+"/"+job+"/result").status_code==409)
        recover(settings,config,job)
        rows.append(dict(control="worker_crash",job_id=job,state=state["state"],extinction=evidence["extinction"]))
        for label,key,value in (("wall","wall_limit_seconds",60),("memory","memory_limit_bytes",128*1024**2),
                                ("scratch","scratch_limit_bytes",4096)):
            STAGE = label
            job=submit(h,path,dataset,method)
            asyncio.run(lower_limit(settings,job,key,value))
            child=spawn()
            require(finish(child)==job)
            state=client.get(path+"/"+job).json()
            require(state["state"]=="failed" and client.get(path+"/"+job+"/result").status_code==409
                    and client.get(asset["download_url"]).content==raw)
            receipt=Path(config["custody_root"])/(job+".receipt.json")
            require(receipt.exists())
            evidence=json.loads(receipt.read_bytes())
            require(evidence["extinction"]=="proved" and evidence["guardian_status"]=="complete")
            if label=="wall":
                require(state["error"]["code"]=="job_timeout")
            elif label=="memory":
                events=dict(line.split() for line in evidence["resources"]["memory_events"].splitlines())
                require(int(events.get("oom_kill",0))>0 or int(events.get("oom_group_kill",0))>0)
            else:
                require(evidence["resources"]["sampled_scratch_peak_bytes"]==4096)
            recover(settings,config,job)
            rows.append(dict(control=label,job_id=job,state=state["state"],error_code=state["error"]["code"],
                             resources=evidence["resources"],failure=evidence["failure"],stop_reason=evidence["stop_reason"]))
        STAGE = "recovery"
        require(asyncio.run(__import__("app.worker",fromlist=["run_one"]).run_one(settings)) is None)
    print(json.dumps(dict(schema="geophysics.profile-host-controls/v1",configuration_sha256=EXPECTED,
                          rows=rows,host_admission=False,production_activated=False),sort_keys=True),flush=True)


if __name__=="__main__":
    try:
        require(len(sys.argv)==4 and sys.argv[1] in ("run","worker") and sys.flags.isolated and sys.dont_write_bytecode)
        sys.path[:0]=[str(BASE/"source"),str(BASE/"source/tests/api")]
        os.environ["GEOPHYSICS_DB_PATH"] = str(Path(bind()["data_root"])/"api.sqlite3")
        config=bind()
        if sys.argv[1]=="worker":
            worker(config)
        else:
            main(config)
    except BaseException:
        print("profile_host_controls_failed:"+STAGE,file=sys.stderr,flush=True)
        raise SystemExit(2) from None
