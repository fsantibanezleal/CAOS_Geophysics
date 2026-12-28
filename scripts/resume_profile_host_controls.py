"""Resume the isolated control lane after a proved worker loss. Never repeat nominal jobs."""
import argparse
import asyncio
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

BASE=Path("/opt/fasl-admission/geophysics/control-5029b2fc")
CONFIG=Path("/etc/fasl/geophysics-profile-host-control-v1.json")
CUSTODY=Path("/srv/fasl-data/geophysics-profile-control-custody-control-5029b2fc")
DATA=Path("/srv/fasl-data/geophysics-profile-control-control-5029b2fc")
EVIDENCE=Path("/var/lib/geophysics-deploy")
BINDING="cbb6337d13f283afb2e253da0fab8a3ce709e3f895e3ee31a023ca6bcd9eefb0"
CONFIG_SHA="51743035ff63a6ff02c8c67676f8cb9009dd38016a9ffe762de63f8d9c502c71"
FAILURE_SHA="57b5d4e002c95e6a5901073618d61645137faf5e7c53ca4f4594833c3a8063b2"
JOB="2bb77db2-0665-4940-9971-4b97e4622583"
STAGE="binding"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok):
    if not ok:
        raise ValueError("resume_refused")


def module_at(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def root(args):
    require(os.geteuid()==0 and sys.flags.isolated and sys.dont_write_bytecode)
    require(re.fullmatch("[0-9a-f]{64}",args.overlay_sha256) and
            sha(Path(__file__).read_bytes())==args.overlay_sha256)
    old=BASE.parent/"ha05-b0f6cf91-r3"
    m=Path("/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json").read_bytes()
    require(sha(m)=="bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0")
    runner=old/"source/scripts/profile_host_admission.py"
    require(sha(runner.read_bytes())==json.loads(m)["files"]["scripts/profile_host_admission.py"])
    mod=module_at("bound_runner",runner)
    _,_,_,account,python=mod.bind(old.name)
    import pwd
    account=pwd.getpwnam("geophysics-control-v1")
    binding_raw=mod.sealed(EVIDENCE/"control-5029b2fc-binding.json",2*1024**2)
    require(sha(binding_raw)==BINDING)
    binding=json.loads(binding_raw)
    mod.verify_source(BASE/"source",binding["files"])
    require(sha(mod.sealed(CONFIG,65536))==CONFIG_SHA)
    failure=mod.sealed(EVIDENCE/"control-5029b2fc-qualification.json",65536)
    require(sha(failure)==FAILURE_SHA and json.loads(failure)["failure_stage"]=="crash")
    crash_raw=mod.sealed(CUSTODY/(JOB+".receipt.json"),65536)
    crash=json.loads(crash_raw)
    require(crash["job_id"]==JOB and crash["configuration_sha256"]==CONFIG_SHA and
            crash["stop_reason"]=="caller_eof" and crash["extinction"]=="proved" and crash["guardian_status"]=="complete")
    config=json.loads(CONFIG.read_bytes())
    out=EVIDENCE/("control-5029b2fc-resume-"+args.overlay_sha256[:12]+".json")
    require(not os.path.lexists(out))
    cmd=mod.worker_command(BASE,BASE.name,config,account,python,Path("/proc/1/ns/net").stat().st_ino)
    unit="geophysics-profile-controls-resume-"+args.overlay_sha256[:12]
    cmd[1]="--unit="+unit
    cmd=["--property=RuntimeMaxSec=4000" if x=="--property=RuntimeMaxSec=40000" else x for x in cmd]
    cmd[-2:]=[str(Path(__file__).resolve()),"worker",args.overlay_sha256]
    try:
        p=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=4050)
    except subprocess.TimeoutExpired:
        subprocess.run(["/usr/bin/systemctl","stop",unit+".service"],timeout=45,check=False)
        raise ValueError("timeout") from None
    require(len(p.stdout)<=65536 and len(p.stderr)<=8192)
    record=dict(schema="geophysics.profile-host-controls-resume/v1",binding_sha256=BINDING,
        original_failure_sha256=FAILURE_SHA,crash_receipt_sha256=sha(crash_raw),overlay_sha256=args.overlay_sha256,
        exit_code=p.returncode,host_admission=False,production_activated=False,stdout_sha256=sha(p.stdout))
    if p.returncode==0:
        result=json.loads(p.stdout)
        require(result["schema"]=="geophysics.profile-host-controls-resumed/v1")
        rows=result["controls"]
        require([r["control"] for r in rows]==["worker_crash_recovery","post_crash_retry","wall","memory","scratch"])
        ids=[r["job_id"] for r in rows]
        require(len(set(ids))==len(ids) and ids[0]==JOB and all(str(__import__("uuid").UUID(j))==j for j in ids))
        for row in rows[1:]:
            raw_receipt=mod.sealed(CUSTODY/(row["job_id"]+".receipt.json"),65536)
            receipt=json.loads(raw_receipt)
            require(receipt["job_id"]==row["job_id"] and receipt["configuration_sha256"]==CONFIG_SHA
                    and receipt["extinction"]=="proved" and receipt["guardian_status"]=="complete")
            row["receipt_sha256"]=sha(raw_receipt)
            if row["control"]=="memory":
                events=dict(line.split() for line in receipt["resources"]["memory_events"].splitlines())
                require(int(events.get("oom_kill",0))>0 or int(events.get("oom_group_kill",0))>0)
            if row["control"]=="scratch":
                require(receipt["resources"]["sampled_scratch_peak_bytes"]==4096)
            if row["control"] in ("wall","memory","scratch"):
                row.update(resources=receipt["resources"],failure=receipt["failure"],stop_reason=receipt["stop_reason"])
        record["controls"]=rows
    else:
        match=re.search(rb"profile_control_resume_failed:(binding|imports|inspect|interrupted|recovery|retry|wall|memory|scratch)\b",p.stderr)
        record["failure_stage"]=match.group(1).decode() if match else "worker"
    raw=json.dumps(record,sort_keys=True,separators=(",",":")).encode()
    fd=os.open(out,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o400)
    try:
        with os.fdopen(os.dup(fd),"wb") as f:
            f.write(raw);f.flush()
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(dict(exit_code=p.returncode,receipt=str(out),receipt_sha256=sha(raw),
                          failure_stage=record.get("failure_stage")),sort_keys=True),flush=True)
    return 0 if p.returncode==0 else 2


def worker(overlay_sha):
    global STAGE
    require(sha(Path(__file__).read_bytes())==overlay_sha)
    STAGE="imports"
    sys.path[:0]=[str(BASE/"source"),str(BASE/"source/tests/api")]
    os.environ["GEOPHYSICS_DB_PATH"]=str(DATA/"api.sqlite3")
    driver=module_at("profile_controls",BASE/"source/scripts/profile_host_controls_driver.py")
    driver.BASE=BASE
    driver.EXPECTED=CONFIG_SHA
    config=driver.bind()
    settings=driver.settings_for(config)
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker
    from app.database import make_engine
    from app.models import ProcessingJob,ObservationDataset
    async def inspect_job():
        engine=make_engine(settings)
        try:
            async with async_sessionmaker(engine,expire_on_commit=False)() as session:
                job=await session.get(ProcessingJob,JOB)
                require(job is not None)
                running=(await session.execute(select(ProcessingJob.id).where(ProcessingJob.state=="running"))).scalars().all()
                dataset=await session.get(ObservationDataset,job.dataset_id)
                return dict(project=job.project_id,dataset=job.dataset_id,method=job.method_id,state=job.state,
                    error=job.error_code,asset=dataset.raw_asset_id,running=running)
        finally:
            await engine.dispose()
    STAGE="inspect"
    initial=asyncio.run(inspect_job())
    require(initial["state"]=="running" and initial["running"]==[JOB])
    # Root has already verified the root-only custody receipt before launching this worker.
    STAGE="interrupted"
    asyncio.run(driver.mark_interrupted(settings))
    after=asyncio.run(inspect_job())
    require(after["state"]=="failed" and after["error"]=="worker_interrupted" and not after["running"])
    STAGE="recovery"
    driver.recover(settings,config,JOB)
    from fastapi.testclient import TestClient
    from app.server import create_app
    from app.bundle import verify_bundle
    from tests.api.conftest import ApiHarness
    from tests.api.test_local_auth import login
    async def capture(*_):
        raise ValueError("unexpected_message")
    app=create_app(settings,capture)
    rows=[dict(control="worker_crash_recovery",job_id=JOB,state=after["state"],error_code=after["error"])]
    with TestClient(app) as client:
        h=ApiHarness(client,app,settings,[])
        require(login(h,username="profile-control-owner@example.org").status_code==204)
        path="/api/projects/"+after["project"]+"/jobs"
        raw=(driver.INPUT_BASE/"slagdump.ohm").read_bytes()
        asset_path="/api/projects/"+after["project"]+"/assets/"+after["asset"]+"/download"
        require(client.get(asset_path).content==raw)
        def submit():
            response=h.request("POST",path,json=dict(dataset_id=after["dataset"],method_id=after["method"],parameters={}))
            require(response.status_code==202)
            return response.json()["job_id"]
        def spawn():
            return subprocess.Popen([sys.executable,"-I","-B",str(BASE/"source/scripts/profile_host_controls_driver.py"),
                                     "worker",str(BASE),CONFIG_SHA],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        STAGE="retry"
        job=submit()
        require(driver.finish(spawn())==job)
        state=client.get(path+"/"+job).json()
        require(state["state"]=="succeeded")
        result=client.get(state["result_url"]).json()
        require(result["numerical_verdict"]=="passed" and result["linux_execution"]["extinction"]=="proved")
        require(verify_bundle(client.get(path+"/"+job+"/export").content)[2]==result)
        rows.append(dict(control="post_crash_retry",job_id=job,state="succeeded"))
        for label,key,value in (("wall","wall_limit_seconds",60),("memory","memory_limit_bytes",128*1024**2),
                                ("scratch","scratch_limit_bytes",4096)):
            STAGE=label
            job=submit()
            asyncio.run(driver.lower_limit(settings,job,key,value))
            require(driver.finish(spawn())==job)
            state=client.get(path+"/"+job).json()
            require(state["state"]=="failed" and client.get(path+"/"+job+"/result").status_code==409
                    and client.get(asset_path).content==raw)
            if label=="wall":
                require(state["error"]["code"]=="job_timeout")
            driver.recover(settings,config,job)
            rows.append(dict(control=label,job_id=job,error_code=state["error"]["code"]))
    STAGE="recovery"
    require(asyncio.run(__import__("app.worker",fromlist=["run_one"]).run_one(settings)) is None)
    print(json.dumps(dict(schema="geophysics.profile-host-controls-resumed/v1",controls=rows),sort_keys=True),flush=True)
    return 0


if __name__=="__main__":
    try:
        p=argparse.ArgumentParser()
        p.add_argument("mode",choices=("root","worker"))
        p.add_argument("overlay_sha256")
        args=p.parse_args()
        require(re.fullmatch("[0-9a-f]{64}",args.overlay_sha256))
        raise SystemExit(root(args) if args.mode=="root" else worker(args.overlay_sha256))
    except Exception:
        print("profile_control_resume_failed:"+STAGE,file=sys.stderr,flush=True)
        raise SystemExit(2) from None
