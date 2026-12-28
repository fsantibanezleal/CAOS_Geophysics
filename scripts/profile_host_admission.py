"""Root-operated HA-05 profile runner. No new sudo rule or production configuration.

The DynamicUser sandbox can request exactly one fixed isolated qualification.
The root controller owns the pipe and runs the already installed diagnostic
worker under its existing account. Default mode performs binding checks only.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import time
import uuid

BASE = Path("/opt/fasl-admission/geophysics")
CONFIG = Path("/etc/fasl/geophysics-profile-host-admission-v1.json")
REQUEST = b"PROFILE_QUALIFY_V1\n"
INPUTS = {"slagdump.ohm", "koenigsee.sgt"}
FIELDS = {"schema", "run_id", "revision", "files", "api_python_sha256", "api_runtime_sha256", "configuration_sha256", "inputs"}
REQUIRED = {"scripts/profile_host_admission.py", "scripts/profile_host_admission_driver.py",
            "app/profile_linux_exec.py", "scripts/profile_linux_supervisor.py", "scripts/stage_service_runtime.py"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "digest")
    return value


def run_id(value):
    require(type(value) is str and re.fullmatch("[a-z0-9][a-z0-9-]{7,63}", value), "run_id")
    return value


def relative(value):
    require(type(value) is str and len(value) <= 240 and
            re.fullmatch(r"[A-Za-z0-9_./-]+", value) and
            all(p not in ("", ".", "..", ".git", "__pycache__") for p in value.split("/")), "source_name")
    return value


def sealed(path, cap):
    require(path.is_absolute(), "absolute_path")
    for parent in path.parents:
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022, "unsealed_parent")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        a = os.fstat(fd)
        require(stat.S_ISREG(a.st_mode) and a.st_uid == 0 and not a.st_mode & 0o022 and 0 <= a.st_size <= cap, "unsealed_file")
        with os.fdopen(os.dup(fd), "rb") as stream:
            raw = stream.read(cap + 1)
        b = os.fstat(fd)
        require(len(raw) == a.st_size and (a.st_dev,a.st_ino,a.st_mtime_ns,a.st_ctime_ns) ==
                (b.st_dev,b.st_ino,b.st_mtime_ns,b.st_ctime_ns), "file_changed")
        return raw
    finally:
        os.close(fd)


def verify_source(root, files):
    require(type(files) is dict and REQUIRED <= set(files) and len(files) <= 4096, "source_inventory")
    for name, value in files.items():
        relative(name)
        digest(value)
    dirs = {str(p) for name in files for p in Path(name).parents if str(p) != "."}
    seen, seen_dirs = set(), set()
    require(root.is_dir() and not root.is_symlink(), "source_root")
    for current, children, leaves in os.walk(root, followlinks=False):
        for child in children:
            path = Path(current) / child
            name = path.relative_to(root).as_posix()
            info = path.lstat()
            require(name in dirs and stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022, "source_directory")
            seen_dirs.add(name)
        for child in leaves:
            path = Path(current) / child
            name = path.relative_to(root).as_posix()
            require(name in files and sha(sealed(path, 8 * 1024**2)) == files[name], "source_hash")
            seen.add(name)
    require(seen == set(files) and seen_dirs == dirs, "source_incomplete")


def bind(identifier):
    import pwd
    base = BASE / run_id(identifier)
    manifest = json.loads(sealed(Path("/etc/fasl") / ("geophysics-profile-host-" + identifier + ".json"), 1024**2))
    require(type(manifest) is dict and set(manifest) == FIELDS and
            manifest["schema"] == "geophysics.profile-host-binding/v1" and manifest["run_id"] == identifier and
            re.fullmatch("[0-9a-f]{40}", manifest["revision"]), "manifest")
    verify_source(base / "source", manifest["files"])
    config_bytes = sealed(CONFIG, 65536)
    require(sha(config_bytes) == digest(manifest["configuration_sha256"]), "configuration_hash")
    config = json.loads(config_bytes)
    require(config["schema"] == "geophysics.profile-linux-config/v3", "configuration_schema")
    account = pwd.getpwnam("geophysics-host-v1")
    require(account.pw_uid == config["uid"] and account.pw_gid == config["gid"] and account.pw_uid >= 1000,
            "isolated_account")
    data = Path(config["data_root"])
    require(data == Path("/srv/fasl-data") / ("geophysics-profile-host-" + identifier) and
            Path(config["custody_root"]) == Path("/srv/fasl-data") / ("geophysics-profile-host-custody-" + identifier),
            "isolated_data")
    info = data.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == account.pw_uid and not info.st_mode & 0o077, "data_owner")
    science = Path(config["source_root"])
    require(science == base / "science-source", "science_root")
    for name, value in config["source_hashes"].items():
        relative(name)
        require(manifest["files"].get(name) == digest(value) and sha(sealed(science / name, 8 * 1024**2)) == value,
                "science_binding")
    require(set(manifest["inputs"]) == INPUTS, "input_set")
    for name, value in manifest["inputs"].items():
        require(sha(sealed(base / "inputs" / name, 8 * 1024**2)) == digest(value), "input_hash")
    python = base / ".venv/bin/python"
    require(sha(sealed(python.resolve(strict=True), 256 * 1024**2)) == digest(manifest["api_python_sha256"]), "api_python_hash")
    runtime_bytes = sealed(Path("/etc/fasl") / ("geophysics-profile-host-" + identifier + "-runtime.json"), 16 * 1024**2)
    require(sha(runtime_bytes) == digest(manifest["api_runtime_sha256"]), "api_runtime_receipt")
    # Import only after the complete source inventory has been checked.
    sys.path.insert(0, str(base / "source/scripts"))
    from stage_service_runtime import runtime_inventory
    from stage_python_runtime import NAME, RUNTIMES, SHA256, _tree_digest
    interpreter_root = RUNTIMES / NAME
    interpreter_receipt = json.loads(sealed(interpreter_root / "runtime.json", 65536))
    require(python.resolve(strict=True) == interpreter_root / "python/bin/python3.12" and
            interpreter_receipt["schema"] == "geophysics.python-runtime/v1" and
            interpreter_receipt["distribution_sha256"] == SHA256 and
            interpreter_receipt["tree_sha256"] == _tree_digest(interpreter_root / "python")[0] and
            interpreter_receipt["interpreter"]["sha256"] == manifest["api_python_sha256"], "interpreter_tree")
    require(runtime_inventory(base / ".venv", python) == json.loads(runtime_bytes), "api_runtime_changed")
    for current, dirs, files in os.walk(base / ".venv", followlinks=False):
        for path in [Path(current), *(Path(current) / n for n in dirs + files)]:
            info = path.lstat()
            require(info.st_uid == 0 and (stat.S_ISLNK(info.st_mode) or not info.st_mode & 0o022), "api_runtime_owner")
    lock = Path("/run/fasl-geophysics-profile-launch.lock").lstat()
    require(stat.S_ISREG(lock.st_mode) and lock.st_uid == 0 and lock.st_nlink == 1 and not lock.st_mode & 0o077,
            "existing_supervisor_lock")
    return base, manifest, config, account, python


def controls():
    require(sys.platform == "linux" and os.geteuid() != 0 and os.environ.get("STATE_DIRECTORY"), "dynamic_identity")
    state = Path(os.environ["STATE_DIRECTORY"])
    require(state.is_dir() and state.stat().st_uid == os.geteuid(), "private_state")
    line = next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
    group = Path("/sys/fs/cgroup") / line[3:].lstrip("/")
    require(group.resolve().is_relative_to(Path("/sys/fs/cgroup")), "cgroup")
    values = {k:(group / k).read_text().strip() for k in ("memory.max","memory.swap.max","cpu.max","pids.max")}
    require(values == {"memory.max":str(2*1024**3),"memory.swap.max":"0","cpu.max":"200000 100000","pids.max":"96"}, "limits")
    require(Path("/proc/self/ns/net").stat().st_ino != int(os.environ["GEOPHYSICS_HOST_NETNS_INODE"]), "network")
    status = Path("/proc/self/status").read_text()
    require(re.search(r"^NoNewPrivs:\s+1$", status, re.M) and re.search(r"^CapEff:\s+0+$", status, re.M), "privileges")
    return values


def sandbox():
    values = controls()
    print(REQUEST.decode().strip(), flush=True)
    response = sys.stdin.buffer.readline(65537)
    require(0 < len(response) <= 65536 and response.endswith(b"\n"), "controller_response")
    result = json.loads(response)
    print(json.dumps({"sandbox_controls":values,"controller":result},sort_keys=True), flush=True)


def command(base, identifier, host_netns):
    state = "geophysics-profile-host-" + run_id(identifier) + "-" + uuid.uuid4().hex
    return ["/usr/bin/systemd-run","--unit="+state,"--wait","--pipe",
            "--property=DynamicUser=yes","--property=StateDirectory="+state,"--property=StateDirectoryMode=0700",
            "--property=WorkingDirectory="+str(base/"source"),"--property=ProtectSystem=strict",
            "--property=ProtectHome=yes","--property=PrivateTmp=yes","--property=PrivateDevices=yes",
            "--property=PrivateNetwork=yes","--property=NoNewPrivileges=yes","--property=RestrictSUIDSGID=yes",
            "--property=ProtectKernelTunables=yes","--property=ProtectKernelModules=yes",
            "--property=ProtectControlGroups=yes","--property=RestrictRealtime=yes","--property=CapabilityBoundingSet=",
            "--property=TasksMax=96","--property=MemoryHigh=1536M","--property=MemoryMax=2G",
            "--property=MemorySwapMax=0","--property=CPUQuota=200%","--property=RuntimeMaxSec=43200",
            "--property=UMask=0077","--setenv=GEOPHYSICS_HOST_NETNS_INODE="+str(host_netns),
            "/usr/bin/python3","-I","-B",str(base/"source/scripts/profile_host_admission.py"),"sandbox"]


def worker_command(base, identifier, config, account, python, host_netns):
    # A separate static identity is necessary for the existing narrow sudo rule.
    # NNP and RestrictSUIDSGID would prevent that rule from working.
    state = "geophysics-profile-worker-" + run_id(identifier) + "-" + uuid.uuid4().hex
    paths = " ".join((config["data_root"],config["custody_root"],"/run/fasl-geophysics-profile-launch.lock"))
    return ["/usr/bin/systemd-run","--unit="+state,"--wait","--pipe",
            "--property=User="+account.pw_name,"--property=Group="+str(account.pw_gid),
            "--property=WorkingDirectory="+str(base/"source"),
            "--property=ProtectSystem=strict","--property=ReadWritePaths="+paths,
            "--property=ProtectHome=yes","--property=PrivateNetwork=yes","--property=PrivateTmp=yes",
            "--property=ProtectControlGroups=yes","--property=NoNewPrivileges=no",
            "--property=RestrictSUIDSGID=no","--property=MemoryMax=2G","--property=MemorySwapMax=0",
            "--property=CPUQuota=200%","--property=TasksMax=96","--property=RuntimeMaxSec=40000",
            "--property=UMask=0077","--setenv=PYTHONDONTWRITEBYTECODE=1",
            "--setenv=OMP_NUM_THREADS=1","--setenv=OPENBLAS_NUM_THREADS=1",
            "--setenv=MKL_NUM_THREADS=1","--setenv=NUMEXPR_NUM_THREADS=1",
            "--setenv=GEOPHYSICS_HOST_NETNS_INODE="+str(host_netns),
            str(python),"-I","-B",str(base/"source/scripts/profile_host_admission_driver.py"),str(base)]


def bounded_worker(argv):
    process = subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    output, errors = bytearray(), bytearray()
    streams = {process.stdout:output,process.stderr:errors}
    deadline = time.monotonic() + 40010
    try:
        while streams:
            remaining = deadline - time.monotonic()
            require(remaining > 0, "worker_timeout")
            ready = select.select(list(streams),[],[],remaining)[0]
            require(ready, "worker_timeout")
            for stream in ready:
                block = os.read(stream.fileno(),4096)
                if not block:
                    del streams[stream]
                    continue
                streams[stream].extend(block)
                require(len(streams[stream]) <= 65536, "worker_output_bound")
        status = process.wait(timeout=30)
        if status:
            match = re.search(rb"profile_host_worker_failed:(controls|migration|api|job|summary)\b",errors)
            raise ValueError("worker_stage_"+match.group(1).decode() if match else "isolated_worker_failed")
        require(len(output) <= 60000, "worker_output_bound")
        return json.loads(output)
    finally:
        process.stdout.close()
        process.stderr.close()
        # The transient unit has a hard RuntimeMaxSec. Do not signal or adopt
        # any other unit when the client fails or the pipe is interrupted.
        if process.poll() is None:
            process.wait(timeout=max(1,deadline-time.monotonic()))


def controller(identifier, qualify):
    require(sys.platform == "linux" and os.geteuid() == 0 and sys.flags.isolated and sys.dont_write_bytecode, "root_operator")
    base, manifest, config, account, python = bind(identifier)
    # The trusted controller owns both ends. The sandbox cannot select a command,
    # path, identity, privilege or job. The existing fixed-account guardian is
    # outside the NNP/private-network sandbox and retains its original authority.
    host_netns = Path("/proc/1/ns/net").stat().st_ino
    process = subprocess.Popen(command(base, identifier, host_netns), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        require(select.select([process.stdout],[],[],30)[0], "sandbox_start_timeout")
        request = process.stdout.readline(128)
        require(request == REQUEST, "sandbox_request")
        result = {"mode":"binding-only","revision":manifest["revision"],"configuration_sha256":manifest["configuration_sha256"],
                  "host_admission":False}
        if qualify:
            # The pre-existing diagnostic account needs its narrow sudo rule.
            # Do not apply NNP here: it would disable that rule.
            receipt = bounded_worker(worker_command(base,identifier,config,account,python,host_netns))
            require(receipt["revision"] == manifest["revision"] and receipt["configuration_sha256"] ==
                    manifest["configuration_sha256"], "worker_receipt_binding")
            result.update(mode="qualified-runs", worker=receipt)
        process.stdin.write(json.dumps(result,sort_keys=True).encode()+b"\n")
        process.stdin.close()
        output = process.stdout.read(65537)
        require(len(output) <= 65536 and process.wait(timeout=30) == 0, "sandbox_completion")
        sys.stdout.buffer.write(output)
    finally:
        if process.stdin and not process.stdin.closed:
            process.stdin.close()
        process.stdout.close()
        if process.poll() is None:
            process.wait(timeout=43210)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("sandbox")
    root = sub.add_parser("controller")
    root.add_argument("run_id", type=run_id)
    root.add_argument("--qualify", action="store_true", help="Run 20 authenticated jobs per method")
    args = parser.parse_args()
    if args.mode == "sandbox":
        sandbox()
    else:
        controller(args.run_id,args.qualify)


if __name__ == "__main__":
    try:
        main()
    except (ValueError,OSError,KeyError,TypeError,StopIteration,subprocess.SubprocessError) as error:
        reason = str(error)
        if reason not in {"worker_stage_controls","worker_stage_migration","worker_stage_api",
                          "worker_stage_job","worker_stage_summary"}:
            reason = "profile_host_admission_refused"
        print(reason,file=sys.stderr)
        sys.exit(2)
