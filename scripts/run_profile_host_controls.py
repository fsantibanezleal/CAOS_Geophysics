"""Root-only launcher for the separately sealed profile control lane."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_once(path, body):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o400)
    try:
        with os.fdopen(os.dup(fd),"wb") as out:
            out.write(body)
            out.flush()
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id",required=True)
    p.add_argument("--binding-sha256",required=True)
    a=p.parse_args()
    require(os.geteuid()==0 and sys.flags.isolated and sys.dont_write_bytecode,"root")
    require(re.fullmatch(r"control-[0-9a-f]{8}",a.run_id) and
            re.fullmatch("[0-9a-f]{64}",a.binding_sha256),"arguments")
    evidence=Path("/var/lib/geophysics-deploy")
    binding_path=evidence/(a.run_id+"-binding.json")
    output=evidence/(a.run_id+"-qualification.json")
    require(not os.path.lexists(output),"existing_result")
    old=Path("/opt/fasl-admission/geophysics/ha05-b0f6cf91-r3")
    manifest=Path("/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json")
    require(sha(manifest.read_bytes())=="bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0","base_manifest")
    base_manifest=json.loads(manifest.read_bytes())
    runner=old/"source/scripts/profile_host_admission.py"
    require(sha(runner.read_bytes())==base_manifest["files"]["scripts/profile_host_admission.py"],"base_runner")
    spec=importlib.util.spec_from_file_location("bound_profile_runner",runner)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _,_,_,_,python=mod.bind(old.name)
    binding_raw=mod.sealed(binding_path,2*1024**2)
    require(sha(binding_raw)==a.binding_sha256,"binding_digest")
    b=json.loads(binding_raw)
    base=old.parent/a.run_id
    require(b["schema"]=="geophysics.profile-host-control-binding/v1" and b["run_id"]==a.run_id and
            b["source_root"]==str(base/"source") and b["api_runtime_root"]==str(old/".venv") and
            b["api_runtime_sha256"]==base_manifest["api_runtime_sha256"],"binding")
    mod.verify_source(base/"source",b["files"])
    config_raw=mod.sealed(Path("/etc/fasl/geophysics-profile-host-control-v1.json"),65536)
    require(sha(config_raw)==b["configuration_sha256"],"configuration_digest")
    config=json.loads(config_raw)
    account=pwd.getpwnam("geophysics-control-v1")
    require(config["uid"]==account.pw_uid and config["gid"]==account.pw_gid and
            config["source_root"]==str(base/"science-source") and
            config["data_root"]=="/srv/fasl-data/geophysics-profile-control-"+a.run_id and
            config["custody_root"]=="/srv/fasl-data/geophysics-profile-control-custody-"+a.run_id,"control_identity")
    for name,digest in config["source_hashes"].items():
        require(sha(mod.sealed(base/"science-source"/name,8*1024**2))==digest,"science_source")
    argv=mod.worker_command(base,a.run_id,config,account,python,Path("/proc/1/ns/net").stat().st_ino)
    argv[-2:]=[str(base/"source/scripts/profile_host_controls_driver.py"),"run",str(base),b["configuration_sha256"]]
    unit="geophysics-profile-controls-"+a.run_id
    argv[1]="--unit="+unit
    argv=["--property=RuntimeMaxSec=6000" if v=="--property=RuntimeMaxSec=40000" else v for v in argv]
    try:
        result=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=6050)
    except subprocess.TimeoutExpired:
        subprocess.run(["/usr/bin/systemctl","stop",unit+".service"],timeout=45,check=False)
        raise ValueError("control_timeout") from None
    require(len(result.stdout)<=65536 and len(result.stderr)<=8192,"output_bound")
    record=dict(schema="geophysics.profile-host-control-result/v1",run_id=a.run_id,
        binding_sha256=a.binding_sha256,configuration_sha256=b["configuration_sha256"],
        overlay_revision=b["overlay_revision"],exit_code=result.returncode,stdout_sha256=sha(result.stdout),
        host_admission=False,production_activated=False)
    if result.returncode==0:
        controls=json.loads(result.stdout)
        require(controls["schema"]=="geophysics.profile-host-controls/v1" and
                controls["configuration_sha256"]==b["configuration_sha256"] and len(controls["rows"])==7,"control_result")
        record["controls"]=controls["rows"]
    else:
        match=re.search(rb"profile_host_controls_failed:(binding|migration|nominal|cancel|crash|wall|memory|scratch|recovery)\b",result.stderr)
        record["failure_stage"]=match.group(1).decode() if match else "worker"
    raw=json.dumps(record,sort_keys=True,separators=(",",":")).encode()
    write_once(output,raw)
    print(json.dumps(dict(exit_code=result.returncode,receipt_sha256=sha(raw),
                          receipt=str(output),failure_stage=record.get("failure_stage")),sort_keys=True),flush=True)
    return 0 if result.returncode==0 else 2


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print("profile_control_launcher_refused_preserve_custody",file=sys.stderr)
        raise SystemExit(2) from None
