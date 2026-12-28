"""Root-only, exclusive staging of a profile control lane from a sealed r3 base.

The stdin payload contains only the explicitly listed committed overlay files.
No production paths, services or existing authority files are replaced.
"""
import argparse
import base64
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import stat
import subprocess
import sys

OLD=Path("/opt/fasl-admission/geophysics/ha05-b0f6cf91-r3")
MANIFEST=Path("/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json")
MANIFEST_SHA="bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0"
CONFIG_SHA="6839e0feeb0c95c39f681f1889e03070965775889a0ad19f6d2063102042eeb0"
USER="geophysics-control-v1"
CONFIG=Path("/etc/fasl/geophysics-profile-host-control-v1.json")
RULE=Path("/etc/sudoers.d/fasl-geophysics-profile-host-control-v1")
OVERLAY={"app/config.py","app/profile_execution.py","app/profile_linux_worker.py",
         "app/profile_linux_recovery.py","app/profile_incomplete_recovery.py",
         "scripts/profile_linux_supervisor.py","scripts/install_profile_candidate_v1.py",
         "scripts/profile_host_controls_driver.py","scripts/run_profile_host_controls.py"}
STAGE="arguments"


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exclusive(path, raw, mode):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,mode)
    try:
        with os.fdopen(os.dup(fd),"wb") as stream:
            stream.write(raw)
            stream.flush()
        os.fchmod(fd,mode)
        os.fsync(fd)
    finally:
        os.close(fd)


def load_bound_runner():
    raw=MANIFEST.read_bytes()
    require(sha(raw)==MANIFEST_SHA,"base_manifest")
    manifest=json.loads(raw)
    runner=OLD/"source/scripts/profile_host_admission.py"
    require(sha(runner.read_bytes())==manifest["files"]["scripts/profile_host_admission.py"],"base_runner")
    spec=importlib.util.spec_from_file_location("bound_profile_runner",runner)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    base,_,config,_,python=mod.bind(OLD.name)
    require(base==OLD and sha(Path("/etc/fasl/geophysics-profile-host-admission-v1.json").read_bytes())==CONFIG_SHA,
            "base_configuration")
    return manifest,config,python,mod


def main():
    global STAGE
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id",required=True)
    p.add_argument("--overlay-sha256",required=True)
    p.add_argument("--revision",required=True)
    a=p.parse_args()
    require(os.geteuid()==0 and sys.flags.isolated and sys.dont_write_bytecode,"root_required")
    require(re.fullmatch(r"control-[0-9a-f]{8}",a.run_id) and re.fullmatch("[0-9a-f]{64}",a.overlay_sha256)
            and re.fullmatch("[0-9a-f]{40}",a.revision),"arguments")
    payload=sys.stdin.buffer.read(2*1024**2+1)
    require(len(payload)<=2*1024**2 and sha(payload)==a.overlay_sha256,"overlay_digest")
    with gzip.GzipFile(fileobj=io.BytesIO(payload)) as stream:
        raw=stream.read(8*1024**2+1)
    require(len(raw)<=8*1024**2,"overlay_size")
    overlay=json.loads(raw)
    require(type(overlay) is dict and set(overlay)==OVERLAY,"overlay_members")
    overlay={k:base64.b64decode(v,validate=True) for k,v in overlay.items()}
    require(all(0<len(v)<=2*1024**2 for v in overlay.values()),"overlay_size")
    base=OLD.parent/a.run_id
    data=Path("/srv/fasl-data/geophysics-profile-control-"+a.run_id)
    custody=Path("/srv/fasl-data/geophysics-profile-control-custody-"+a.run_id)
    receipt=Path("/var/lib/geophysics-deploy")/(a.run_id+"-binding.json")
    sealed_config=Path("/var/lib/geophysics-deploy")/(a.run_id+"-config.json")
    require(not any(os.path.lexists(x) for x in (base,data,custody,CONFIG,RULE,receipt,sealed_config)),"existing_target")
    try:
        pwd.getpwnam(USER)
    except KeyError:
        pass
    else:
        raise ValueError("existing_account")
    STAGE="base_binding"
    manifest,old_config,_,runner=load_bound_runner()
    require(all(k in manifest["files"] or k in ("scripts/profile_host_controls_driver.py","scripts/run_profile_host_controls.py") for k in OVERLAY),
            "overlay_base")
    STAGE="source_staging"
    base.mkdir(mode=0o755)
    shutil.copytree(OLD/"source",base/"source")
    shutil.copytree(OLD/"science-source",base/"science-source")
    for name,body in overlay.items():
        dst=base/"source"/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        if dst.exists():
            require(not dst.is_symlink() and dst.is_file(),"overlay_target")
            dst.chmod(0o644)
            dst.write_bytes(body)
            dst.chmod(0o444)
        else:
            exclusive(dst,body,0o444)
    supervisor="scripts/profile_linux_supervisor.py"
    dst=base/"science-source"/supervisor
    require(not dst.is_symlink() and dst.is_file(),"science_target")
    dst.chmod(0o644)
    dst.write_bytes(overlay[supervisor])
    dst.chmod(0o444)
    files={**manifest["files"],**{k:sha(v) for k,v in overlay.items()}}
    runner.verify_source(base/"source",files)
    STAGE="account"
    subprocess.run(["/usr/sbin/useradd","--no-create-home","--user-group","--shell","/usr/sbin/nologin",USER],
                   check=True,capture_output=True,timeout=20)
    account=pwd.getpwnam(USER)
    require(account.pw_uid>=1000 and account.pw_gid>=1000 and os.getgrouplist(USER,account.pw_gid)==[account.pw_gid],
            "account_identity")
    STAGE="custody"
    data.mkdir(mode=0o700)
    os.chown(data,account.pw_uid,account.pw_gid)
    custody.mkdir(mode=0o550)
    os.chown(custody,0,account.pw_gid)
    cfg={**old_config,"source_root":str(base/"science-source"),"data_root":str(data),"custody_root":str(custody),
         "uid":account.pw_uid,"gid":account.pw_gid}
    cfg["source_hashes"]={name:sha((base/"science-source"/name).read_bytes()) for name in old_config["source_hashes"]}
    raw=json.dumps(cfg,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    exclusive(sealed_config,raw,0o400)
    STAGE="install"
    subprocess.run(["/usr/bin/python3","-I","-B",str(base/"source/scripts/install_profile_candidate_v1.py"),
                    "--host-control-v1","--sealed-config",str(sealed_config),"--sha256",sha(raw)],
                   check=True,capture_output=True,timeout=180)
    binding=dict(schema="geophysics.profile-host-control-binding/v1",run_id=a.run_id,
        base_manifest_sha256=MANIFEST_SHA,overlay_sha256=a.overlay_sha256,overlay_revision=a.revision,
        configuration_sha256=sha(raw),files=files,api_runtime_root=str(OLD/".venv"),
        api_runtime_sha256=manifest["api_runtime_sha256"],source_root=str(base/"source"))
    body=json.dumps(binding,sort_keys=True,separators=(",",":")).encode()
    exclusive(receipt,body,0o444)
    print(json.dumps(dict(binding_sha256=sha(body),configuration_sha256=sha(raw),run_id=a.run_id),sort_keys=True))


if __name__=="__main__":
    try:
        main()
    except Exception:
        print("profile_control_staging_refused_preserve_partial:"+STAGE,file=sys.stderr)
        raise SystemExit(2) from None
