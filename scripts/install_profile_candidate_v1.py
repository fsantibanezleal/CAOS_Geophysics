"""Root operator installer for a new isolated candidate lane. Never replaces files.

Run with /usr/bin/python3 -I -B from a verified root-owned checkout. The input
must already be a sealed root-owned v3 configuration, not a worker proposal.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import uuid

CONFIG = Path("/etc/fasl/geophysics-profile-candidate-v1.json")
RULE = Path("/etc/sudoers.d/fasl-geophysics-profile-candidate-v1")
DIAGNOSTIC_CONFIG = Path("/etc/fasl/geophysics-profile-diagnostic-v1.json")
DIAGNOSTIC_RULE = Path("/etc/sudoers.d/fasl-geophysics-profile-diagnostic-v1")
DIAGNOSTIC_V2_CONFIG = Path("/etc/fasl/geophysics-profile-diagnostic-v2.json")
DIAGNOSTIC_V2_RULE = Path("/etc/sudoers.d/fasl-geophysics-profile-diagnostic-v2")
HOST_CONFIG = Path("/etc/fasl/geophysics-profile-host-admission-v1.json")
HOST_RULE = Path("/etc/sudoers.d/fasl-geophysics-profile-host-admission-v1")
CONTROL_CONFIG = Path("/etc/fasl/geophysics-profile-host-control-v1.json")
CONTROL_RULE = Path("/etc/sudoers.d/fasl-geophysics-profile-host-control-v1")


def require(condition, code):
    if not condition:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sealed_file(path, limit):
    require(path.is_absolute() and ".." not in path.parts, "path")
    for parent in path.parents:
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022, "parent")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022
                and 0 < info.st_size <= limit, "sealed_file")
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(limit+1)
        after = os.fstat(fd)
        require(len(raw) == info.st_size and (info.st_dev,info.st_ino,info.st_mtime_ns,info.st_ctime_ns) ==
                (after.st_dev,after.st_ino,after.st_mtime_ns,after.st_ctime_ns), "file_changed")
        return raw
    finally:
        os.close(fd)


def render_rule(user, supervisor, *, diagnostic=False, diagnostic_v2=False, host_admission=False, host_control=False):
    require(re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user) and user != "root", "user")
    require(re.fullmatch(r"/opt/[A-Za-z0-9_./-]+/scripts/profile_linux_supervisor[.]py", supervisor)
            and ".." not in PurePosixPath(supervisor).parts and str(PurePosixPath(supervisor)) == supervisor, "supervisor_path")
    literal = supervisor.replace(".","[.]")
    identifier = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    require(sum((diagnostic,diagnostic_v2,host_admission,host_control)) <= 1, "lane")
    flag = "--host-control-v1" if host_control else "--host-admission-v1" if host_admission else "--diagnostic-v2" if diagnostic_v2 else "--diagnostic-v1" if diagnostic else "--candidate-v1"
    flags = (flag,"--host-control-recover-v1","--host-control-recover-incomplete-v1") if host_control else (flag,)
    return "".join(f"{user} ALL=(root) NOPASSWD: NOSETENV: /usr/bin/python3 ^-I -B {literal} {f} {identifier}$\n"
                   for f in flags).encode()


def create(path, raw, mode):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(os.dup(fd), "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fchmod(fd, mode)
            os.fsync(fd)
        info = os.fstat(fd)
        return info.st_dev,info.st_ino
    except BaseException:
        path.unlink()
        raise
    finally:
        os.close(fd)


def remove_owned(path, identity):
    if identity is not None:
        info = path.lstat()
        require((info.st_dev,info.st_ino) == identity, "installation_changed")
        path.unlink()


def validate_host_paths(config):
    source = Path(config["source_root"])
    require(source.parent.parent == Path("/opt/fasl-admission/geophysics") and source.name == "science-source"
            and re.fullmatch(r"[a-z0-9][a-z0-9-]{7,63}",source.parent.name), "host_source")
    identifier = source.parent.name
    require(config["data_root"] == "/srv/fasl-data/geophysics-profile-host-"+identifier and
            config["custody_root"] == "/srv/fasl-data/geophysics-profile-host-custody-"+identifier, "host_paths")


def validate_control_paths(config):
    source = Path(config["source_root"])
    require(source.parent.parent == Path("/opt/fasl-admission/geophysics") and source.name == "science-source"
            and re.fullmatch(r"[a-z0-9][a-z0-9-]{7,63}",source.parent.name), "control_source")
    require(config["data_root"] == "/srv/fasl-data/geophysics-profile-control-"+source.parent.name and
            config["custody_root"] == "/srv/fasl-data/geophysics-profile-control-custody-"+source.parent.name,
            "control_paths")


def install(input_path, expected_sha, *, diagnostic=False, diagnostic_v2=False, host_admission=False, host_control=False):
    import pwd
    require(os.geteuid() == 0 and sys.flags.isolated and sys.dont_write_bytecode, "root_isolated_required")
    require(re.fullmatch(r"[0-9a-f]{64}",expected_sha), "digest")
    raw = sealed_file(input_path,65536)
    require(sha(raw) == expected_sha, "configuration_digest")
    config = json.loads(raw)
    supervisor = Path(config["source_root"])/"scripts/profile_linux_supervisor.py"
    code = sealed_file(supervisor,2*1024**2)
    require(sha(code) == config["source_hashes"]["scripts/profile_linux_supervisor.py"], "supervisor_digest")
    account = pwd.getpwuid(config["uid"])
    require(account.pw_uid >= 1000 and account.pw_gid == config["gid"], "account_identity")
    if host_admission:
        require(account.pw_name == "geophysics-host-v1", "host_account")
        validate_host_paths(config)
    if host_control:
        require(account.pw_name == "geophysics-control-v1", "control_account")
        validate_control_paths(config)
    rule = render_rule(account.pw_name,str(supervisor),diagnostic=diagnostic,diagnostic_v2=diagnostic_v2,host_admission=host_admission,host_control=host_control)
    config_path = CONTROL_CONFIG if host_control else HOST_CONFIG if host_admission else DIAGNOSTIC_V2_CONFIG if diagnostic_v2 else DIAGNOSTIC_CONFIG if diagnostic else CONFIG
    rule_path = CONTROL_RULE if host_control else HOST_RULE if host_admission else DIAGNOSTIC_V2_RULE if diagnostic_v2 else DIAGNOSTIC_RULE if diagnostic else RULE
    # The ignored temporary sudoers filename is unique and is never an active rule.
    trial = rule_path.with_name(".fasl-geophysics-candidate-"+uuid.uuid4().hex)
    config_id = trial_id = rule_id = None
    try:
        config_id = create(config_path,raw,0o444)
        spec = importlib.util.spec_from_file_location("candidate_supervisor",supervisor)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        checked,_ = module.installation(candidate=not (diagnostic or diagnostic_v2 or host_admission or host_control),diagnostic=diagnostic,
                                        diagnostic_v2=diagnostic_v2,host_admission=host_admission,host_control=host_control)
        require(checked == config, "configuration_changed")
        data = Path(config["data_root"])
        for parent in data.parents:
            info = parent.lstat()
            require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022, "data_parent")
        info = data.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == config["uid"] and not info.st_mode & 0o077, "data_owner")
        custody = module.custody_directory(config)
        os.close(custody)
        trial_id = create(trial,rule,0o440)
        subprocess.run(["/usr/sbin/visudo","-cf",str(trial)],check=True,capture_output=True,timeout=10)
        os.link(trial,rule_path,follow_symlinks=False)  # exclusive, no replacement
        rule_id = trial_id
    except BaseException:
        remove_owned(rule_path,rule_id)
        remove_owned(config_path,config_id)
        raise
    finally:
        remove_owned(trial,trial_id)
    return {"configuration_sha256":expected_sha,"sudoers_sha256":sha(rule),"supervisor_sha256":sha(code)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sealed-config",type=Path,required=True)
    parser.add_argument("--sha256",required=True)
    lanes = parser.add_mutually_exclusive_group()
    lanes.add_argument("--diagnostic",action="store_true",help="install only the separate diagnostic-v1 authority")
    lanes.add_argument("--diagnostic-v2",action="store_true",help="install only the separate diagnostic-v2 authority")
    lanes.add_argument("--host-admission-v1",action="store_true",help="install only the separate host admission authority")
    lanes.add_argument("--host-control-v1",action="store_true",help="install only the isolated host control authority")
    args = parser.parse_args()
    print(json.dumps(install(args.sealed_config,args.sha256,diagnostic=args.diagnostic,
                            diagnostic_v2=args.diagnostic_v2,host_admission=args.host_admission_v1,
                            host_control=args.host_control_v1),sort_keys=True))
