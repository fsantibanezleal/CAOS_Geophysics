"""Fixed installation-owned Linux profile launcher. No public activation.

Run only through the reviewed narrowly scoped operator command. The configured
source/runtime are immutable installations; this script never installs packages.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import select
import signal
import stat
import subprocess
import sys
import time

sys.dont_write_bytecode = True

CONFIG = Path("/etc/fasl/geophysics-profile-runtime.json")
CANDIDATE_CONFIG = Path("/etc/fasl/geophysics-profile-candidate-v1.json")
DIAGNOSTIC_CONFIG = Path("/etc/fasl/geophysics-profile-diagnostic-v1.json")
DIAGNOSTIC_V2_CONFIG = Path("/etc/fasl/geophysics-profile-diagnostic-v2.json")
HOST_ADMISSION_CONFIG = Path("/etc/fasl/geophysics-profile-host-admission-v1.json")
HOST_CONTROL_CONFIG = Path("/etc/fasl/geophysics-profile-host-control-v1.json")
MAX_PACKET = 6*1024**2
MAX_CAPTURE = 32*1024**2

# Only these constant labels may enter a failed prelaunch receipt. Exception
# messages can contain private paths or uploaded data and must never be copied.
PRELAUNCH_PHASES = frozenset(("stage_check","input_copy","launch_record","custody_persist",
                             "unit_check","cancel_check","guardian_start","systemd_submit"))
PRELAUNCH_REASONS = frozenset(("unknown_host_stage","held_identity","leaf","recovery_member_owner",
                              "capture_member","capture_changed","incomplete_scratch_debt",
                              "incomplete_unknown_member","incomplete_directory_owner","custody_manifest_identity",
                              "custody_member_hash","custody_authority_record","custody_receipt_cap",
                              "custody_unknown_name","custody_changed_owner","custody_directory_type",
                              "custody_record_type","unit_already_present","cancelled_before_launch",
                              "cancel_frame","guardian_not_ready","guardian_scope_present","guardian_privilege",
                              "guardian_transport_input","manager_library_changed","guardian_bus_call",
                              "guardian_bus_reply","guardian_scope","guardian_scope_limits","guardian_manager_response",
                              "guardian_scope_readback","guardian_scope_membership","guardian_died_during_enrollment"))


def prelaunch_failure(phase,error):
    """Return a closed diagnostic code, never an exception message or path."""
    phase = phase if phase in PRELAUNCH_PHASES else "unknown_phase"
    args = error.args
    if isinstance(error,ValueError) and len(args) == 1 and type(args[0]) is str and args[0] in PRELAUNCH_REASONS:
        reason = args[0]
    elif isinstance(error,OSError):
        reason = "os_error"
    elif isinstance(error,subprocess.SubprocessError):
        reason = "subprocess_error"
    elif isinstance(error,ValueError):
        reason = "invalid_value"
    else:
        reason = "unexpected_error"
    return "prelaunch_"+phase+"_"+reason


def require(value, code="profile_supervision_refused"):
    if not value:
        raise ValueError(code)


def scratch_allocation(fd, limit):
    """Allocated tmpfs bytes at this instant, excluding separately bound inputs."""
    capacity = os.fstatvfs(fd)
    total = capacity.f_blocks * capacity.f_frsize
    free = capacity.f_bfree * capacity.f_frsize
    require(total == limit and 0 <= free <= total,"scratch_mount_changed")
    return total-free


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(info):
    # Reads can legitimately update atime; do not mistake that for byte mutation.
    return (info.st_dev,info.st_ino,info.st_mode,info.st_nlink,info.st_uid,info.st_gid,
            info.st_size,info.st_mtime_ns,info.st_ctime_ns)


def pairs(items):
    result = {}
    for key,value in items:
        require(key not in result,"duplicate_key")
        result[key] = value
    return result


def decode(raw, cap):
    require(type(raw) is bytes and 0 < len(raw) <= cap,"packet_size")
    value = json.loads(raw.decode("utf-8","strict"),object_pairs_hook=pairs,
                       parse_constant=lambda _:require(False,"nonfinite_json"))
    # Serialization also rejects overflowed floating literals and invalid Unicode.
    json.dumps(value,allow_nan=False).encode("utf-8","strict")
    return value


def root_regular(path, cap, *, allow_empty=False):
    """Installation files only; workers must not be able to rewrite parents."""
    require(path.is_absolute(),"installation_path")
    # The installed runtime/closure includes explicitly pinned interpreter and
    # root-owned usrmerge/soname links. Validate their immutable parents, then
    # inspect the resolved regular file; a worker-owned link is never followed.
    for alias in (path,*path.parents):
        info = alias.lstat()
        require(info.st_uid == 0,"installation_owner")
        require(stat.S_ISLNK(info.st_mode) or not info.st_mode & 0o022,"installation_writable")
    path = path.resolve(strict=True)
    for parent in path.parents:
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,"installation_parent")
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022
                and (0 if allow_empty else 1) <= info.st_size <= cap,"installation_file")
        with os.fdopen(os.dup(fd),"rb") as stream:
            raw = stream.read(cap+1)
        require(len(raw) == info.st_size and identity(os.fstat(fd)) == identity(info),"installation_changed")
        return raw
    finally:
        os.close(fd)


def validate_inventory(observed, expected):
    """Exact sealed name/identity policy; snapshots alone are not OS evidence."""
    require(type(observed) is dict and type(expected) is dict and
            0 < len(expected) <= 12000 and set(observed) == set(expected),"import_name_set")
    common = {"kind","uid","gid","mode","dev","ino"}
    for name,record in expected.items():
        require(type(name) is str and name != "." and 0 < len(name) <= 4096 and "\\" not in name and
                "\x00" not in name and not PurePosixPath(name).is_absolute() and
                str(PurePosixPath(name)) == name and ".." not in PurePosixPath(name).parts,"import_name")
        require(type(record) is dict and record.get("kind") in ("file","directory","link"),"import_kind")
        keys = common | ({"bytes","sha256"} if record["kind"] == "file" else
                         {"target"} if record["kind"] == "link" else set())
        require(set(record) == keys,"import_record_fields")
        for key in ("uid","gid","dev","ino"):
            require(type(record[key]) is int and record[key] >= 0,"import_identity")
        require(record["uid"] == 0 and type(record["mode"]) is str and
                re.fullmatch(r"0o[0-7]{3,4}",record["mode"]),"import_owner_mode")
        mode = int(record["mode"],8)
        require(mode <= 0o7777 and (record["kind"] == "link" or not mode & 0o022),"import_writable")
        if record["kind"] == "file":
            require(type(record["bytes"]) is int and 0 <= record["bytes"] <= 128*1024**2 and
                    type(record["sha256"]) is str and re.fullmatch("[a-f0-9]{64}",record["sha256"]),"import_file")
        elif record["kind"] == "link":
            require(type(record["target"]) is str and 0 < len(record["target"]) <= 4096 and
                    "\x00" not in record["target"],"import_link")
        require(observed[name] == record,"import_entry_changed")


def snapshot_tree(root, boundary):
    """No-follow census of immutable installed names, including empty files."""
    require(root.is_absolute() and root.resolve(strict=True).is_relative_to(boundary),"import_root")
    for parent in (root,*root.parents):
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,"import_parent")
    records, pending = {}, [root]
    while pending:
        parent = pending.pop()
        with os.scandir(parent) as entries:
            for entry in entries:
                require(len(records) < 12000,"import_entry_limit")
                member = Path(entry.path)
                info = entry.stat(follow_symlinks=False)
                record = dict(uid=info.st_uid,gid=info.st_gid,mode=oct(stat.S_IMODE(info.st_mode)),
                              dev=info.st_dev,ino=info.st_ino)
                require(info.st_uid == 0 and (stat.S_ISLNK(info.st_mode) or not info.st_mode & 0o022),"import_writable")
                if stat.S_ISLNK(info.st_mode):
                    resolved = member.resolve(strict=True)
                    require(resolved.is_relative_to(boundary),"import_link_escape")
                    # Validate target and every alias/resolved parent as immutable.
                    if resolved.is_dir():
                        for target_parent in (resolved,*resolved.parents):
                            target_info = target_parent.lstat()
                            require(stat.S_ISDIR(target_info.st_mode) and target_info.st_uid == 0
                                    and not target_info.st_mode & 0o022,"import_link_directory")
                    else:
                        root_regular(member,128*1024**2,allow_empty=True)
                    record.update(kind="link",target=os.readlink(member))
                elif stat.S_ISDIR(info.st_mode):
                    record.update(kind="directory")
                    pending.append(member)
                else:
                    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,"import_special_entry")
                    body = root_regular(member,128*1024**2,allow_empty=True)
                    require(identity(member.lstat()) == identity(info),"import_entry_race")
                    record.update(kind="file",bytes=len(body),sha256=sha(body))
                records[member.relative_to(root).as_posix()] = record
    return records


def verify_import_closure(configuration, module):
    body = root_regular(Path(configuration["import_closure"]),8*1024**2)
    require(sha(body) == configuration["import_closure_sha256"],"import_closure_changed")
    closure = decode(body,8*1024**2)
    require(closure["schema"] == "geophysics.private-profile-import-closure/v1" and
            closure["runtime"] == configuration["environment_root"] and
            closure["original_environment_sha256"] == configuration["environment_sha256"] and
            closure["production_activated"] is False and closure["startup_hooks"] == [],"import_closure_identity")
    runtime = Path(configuration["environment_root"])
    for name,root in (("runtime_files",runtime/"runtime"),("profile_env_files",runtime/"profile-env")):
        validate_inventory(snapshot_tree(root,runtime),closure[name])
    # Code names are independent of the older runtime qualification's producer.
    source = Path(configuration["source_root"])
    observed = snapshot_tree(source,source)
    validate_inventory(observed,observed)
    names = set(module.SOURCE_FILES)
    for name in module.SOURCE_FILES:
        names.update(str(p) for p in PurePosixPath(name).parents if str(p) != ".")
    require(set(observed) == names,"source_import_name_set")
    for name,digest in configuration["source_hashes"].items():
        require(observed[name]["kind"] == "file" and observed[name]["sha256"] == digest,"source_changed")
    for name,record in closure["elf_closure"].items():
        require(sha(root_regular(Path(name),128*1024**2)) == record["sha256"],"native_closure_changed")
        for absent in record["absent_runpath"]:
            require(type(absent) is str and Path(absent).is_absolute() and
                    not Path(absent).exists() and not Path(absent).is_symlink(),"unexpected_runpath")


def verify_executing_supervisor(configuration):
    expected = Path(configuration["source_root"])/"scripts/profile_linux_supervisor.py"
    require(Path(__file__).resolve() == expected,"executing_supervisor_changed")
    require(sha(root_regular(expected,2*1024**2)) ==
            configuration["source_hashes"]["scripts/profile_linux_supervisor.py"],"executing_supervisor_changed")


def installation(*,candidate=False,diagnostic=False,diagnostic_v2=False,host_admission=False,host_control=False):
    require(sum((candidate,diagnostic,diagnostic_v2,host_admission,host_control)) <= 1,"supervisor_authority")
    config_path = (HOST_CONTROL_CONFIG if host_control else HOST_ADMISSION_CONFIG if host_admission else DIAGNOSTIC_V2_CONFIG if diagnostic_v2 else DIAGNOSTIC_CONFIG if diagnostic else
                   CANDIDATE_CONFIG if candidate else CONFIG)
    configuration = decode(root_regular(config_path,65536),65536)
    source = Path(configuration["source_root"])
    require(source.is_absolute() and ".." not in source.parts,"source_path")
    module_path = source/"app/profile_linux_exec.py"
    raw = root_regular(module_path,1024**2)
    require(sha(raw) == configuration["source_hashes"]["app/profile_linux_exec.py"],"constructor_changed")
    spec = importlib.util.spec_from_file_location("_trusted_profile_linux_constructor",module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.validate_configuration(configuration)
    require(sha(root_regular(Path(configuration["systemd_library"]),8*1024**2)) ==
            configuration["systemd_library_sha256"],"manager_library_changed")
    if candidate or diagnostic or diagnostic_v2 or host_admission or host_control:
        active = decode(root_regular(CONFIG,65536),65536)
        module.validate_candidate_isolation(configuration,active)
    if diagnostic or diagnostic_v2 or host_admission or host_control:
        previous = decode(root_regular(CANDIDATE_CONFIG,65536),65536)
        module.validate_candidate_isolation(configuration,previous)
    if diagnostic_v2 or host_admission or host_control:
        previous_diagnostic = decode(root_regular(DIAGNOSTIC_CONFIG,65536),65536)
        module.validate_candidate_isolation(configuration,previous_diagnostic)
    if host_admission or host_control:
        previous_v2 = decode(root_regular(DIAGNOSTIC_V2_CONFIG,65536),65536)
        module.validate_candidate_isolation(configuration,previous_v2)
    if host_control:
        previous_host = decode(root_regular(HOST_ADMISSION_CONFIG,65536),65536)
        module.validate_candidate_isolation(configuration,previous_host)
    verify_executing_supervisor(configuration)
    for name,digest in configuration["source_hashes"].items():
        require(sha(root_regular(source/name,2*1024**2)) == digest,"source_changed")
    runtime = Path(configuration["environment_root"])
    environment = decode(root_regular(runtime/"environment.json",4*1024**2),4*1024**2)
    require(sha(root_regular(runtime/"environment.json",4*1024**2)) == configuration["environment_sha256"],"environment_changed")
    require(environment["schema"] == "geophysics-private-profile-environment-1" and
            environment["python"] == configuration["python"],"environment_identity")
    require(environment["pins"] == {"numpy":"2.5.3","scipy":"1.17.1","pygimli":"1.6.1",
            "pgcore":"1.6.0","scooby":"0.12.0","setuptools":"84.0.0"},"runtime_versions")
    verify_import_closure(configuration,module)
    python = Path(configuration["python"]).resolve(strict=True)
    require(python.is_relative_to(runtime) and sha(root_regular(python,256*1024**2)) == configuration["python_sha256"],"interpreter_changed")
    return configuration,module


def _nonroot_regular(path, cap):
    require(os.geteuid() != 0,"reader_privilege")
    for part in (path,*path.parents):
        require(not part.is_symlink(),"input_link")
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= cap,"input_size")
        with os.fdopen(os.dup(fd),"rb") as stream:
            raw = stream.read(cap+1)
        require(len(raw) == info.st_size and identity(os.fstat(fd)) == identity(info),"input_changed")
        return raw
    finally:
        os.close(fd)


def _query(configuration, identifier, module, *, recovery=False):
    """Called only after irrevocable ID drop; root never opens SQLite/WAL."""
    import sqlite3
    from uuid import UUID
    root = Path(configuration["data_root"])
    database = root/"api.sqlite3"
    require(os.geteuid() == configuration["uid"] and not database.is_symlink(),"reader_identity")
    connection = sqlite3.connect("file:"+str(database)+"?mode=ro",uri=True,timeout=1)
    connection.row_factory = sqlite3.Row
    deadline = time.monotonic()+3
    connection.set_progress_handler(lambda: int(time.monotonic()>deadline),1000)
    try:
        def row(table, keys, key):
            # Names are constant module-owned tuples, not supplied SQL identifiers.
            value = connection.execute("SELECT "+",".join(sorted(keys))+" FROM "+table+" WHERE id=?",(key,)).fetchone()
            require(value is not None,"relation_missing")
            result = dict(value)
            owner = result["owner_id"]
            require(type(owner) is str and re.fullmatch(r"[a-f0-9]{32}|[a-f0-9-]{36}",owner),"sql_owner")
            result["owner_id"] = str(UUID(owner))
            return result
        job = row("processing_jobs",module.JOB_KEYS,identifier)
        require(type(job["cancel_requested"]) is int and job["cancel_requested"] in (0,1),"sql_cancel")
        job["cancel_requested"] = bool(job["cancel_requested"])
        for key in ("request_json","preflight"):
            require(type(job[key]) is str,"sql_json")
            job[key] = decode(job[key].encode(),65536)
        dataset = row("observation_datasets",module.DATA_KEYS,job["dataset_id"])
        raw = row("raw_assets",module.RAW_KEYS,dataset["raw_asset_id"])
        origin = row("source_records",module.ORIGIN_KEYS,raw["source_id"])
        project = connection.execute("SELECT owner_id FROM projects WHERE id=?",(job["project_id"],)).fetchone()
        require(project is not None and str(UUID(project[0])) == job["owner_id"],"project_owner")
        if recovery:
            module.construct_recorded_launch(configuration,job,dataset,raw,origin)
            return dict(job=job,dataset=dataset,raw=raw,origin=origin,bodies={})
        module.construct_launch(configuration,job,dataset,raw,origin)
        bodies = {}
        for name,value,cap in (("original",raw,1000000),("dataset.json",dataset,2*1024**2)):
            body = _nonroot_regular(root/value["storage_key"],cap)
            require(len(body) == value["byte_count"] and sha(body) == value["sha256"],"original_identity")
            bodies[name] = base64.b64encode(body).decode("ascii")
        return dict(job=job,dataset=dataset,raw=raw,origin=origin,bodies=bodies)
    finally:
        connection.close()


def nonroot_query(configuration, identifier, module, *, recovery=False):
    """Anonymous bounded response; native DB/file access has no root privilege."""
    import resource
    reader,writer = os.pipe()
    try:
        pid = os.fork()
    except BaseException:
        os.close(reader)
        os.close(writer)
        raise
    if pid == 0:
        os.close(reader)
        try:
            # Do not hand the SQLite reader root lock/custody/pidfd descriptors.
            # Inherited flock descriptions can otherwise unlock the parent.
            for name in os.listdir("/proc/self/fd"):
                fd = int(name)
                if fd != writer:
                    try:
                        os.close(fd)
                    except OSError:
                        pass  # The directory iterator's own temporary fd closed.
            os.setgroups([])
            os.setgid(configuration["gid"])
            os.setuid(configuration["uid"])
            os.environ.clear()
            resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
            resource.setrlimit(resource.RLIMIT_CPU,(5,5))
            response = module.canonical(_query(configuration,identifier,module,recovery=recovery))
            require(len(response) <= MAX_PACKET,"reader_packet_size")
            with os.fdopen(writer,"wb") as stream:
                stream.write(response)
            os._exit(0)
        except BaseException:
            os._exit(2)
    os.close(writer)
    chunks = bytearray()
    reaped = False
    deadline = time.monotonic()+8
    try:
        while True:
            require(time.monotonic()<deadline,"reader_timeout")
            ready,_,_ = select.select([reader],[],[],min(.2,max(0,deadline-time.monotonic())))
            if not ready:
                continue
            part = os.read(reader,65536)
            if not part:
                break
            require(len(chunks)+len(part) <= MAX_PACKET,"reader_packet_size")
            chunks.extend(part)
        _,status = os.waitpid(pid,0)
        reaped = True
        require(os.waitstatus_to_exitcode(status) == 0,"reader_refused")
        return decode(bytes(chunks),MAX_PACKET)
    except BaseException:
        if not reaped:
            # Only the owned unreaped fork protects this numerical PID. An
            # exit/decode refusal after waitpid must never signal it again.
            try:
                os.kill(pid,9)
            except ProcessLookupError:
                pass
            try:
                os.waitpid(pid,0)
            except ChildProcessError:
                pass
        raise
    finally:
        os.close(reader)


def show(unit):
    names = ("MainPID","SubState","Result","ExecMainStatus","ControlGroup")
    command = ["/usr/bin/systemctl","show",unit,"--no-pager",*["--property="+key for key in names]]
    result = subprocess.run(command,capture_output=True,timeout=3,check=True)
    require(len(result.stdout) <= 8192,"manager_response")
    return dict(line.split("=",1) for line in result.stdout.decode("ascii").splitlines())


def final_unit_cpu(unit):
    """Read the retained systemd unit counter after the entire unit has exited."""
    require(re.fullmatch(r"geophysics-profile-[a-f0-9-]{36}\.service",unit),"cpu_unit")
    result = subprocess.run(["/usr/bin/systemctl","show",unit,"--no-pager",
                             *["--property="+key for key in
                               ("MainPID","SubState","Result","CPUUsageNSec")]],
                            capture_output=True,timeout=3,check=True)
    require(len(result.stdout) <= 8192,"cpu_manager_response")
    fields = dict(line.split("=",1) for line in result.stdout.decode("ascii").splitlines())
    state, result = fields.get("SubState"), fields.get("Result")
    require(fields.get("MainPID") == "0" and
            ((state == "exited" and result == "success") or
             (state == "failed" and result not in (None,"","success"))),"cpu_not_final")
    usage = fields.get("CPUUsageNSec","")
    require(re.fullmatch(r"[0-9]{1,19}",usage) and 0 < int(usage) < 2**63,"cpu_unavailable")
    return dict(schema="geophysics.profile-unit-cpu/v1",unit=unit,source="systemd-CPUUsageNSec",
                scope="unit_and_descendants",usage_ns=int(usage),final=True)


def stop(unit):
    require(re.fullmatch(r"geophysics-profile-[a-f0-9-]{36}\.service",unit),"guardian_unit")
    result = subprocess.run(["/usr/bin/systemctl","stop",unit],capture_output=True,timeout=5,check=False)
    if result.returncode:
        # Parent and guardian both drain. systemd may already have collected
        # this transient unit; only actual manager AND kernel absence permit
        # that repeated stop. Timeouts/unreadable state still propagate.
        state = subprocess.run(["/usr/bin/systemctl","show",unit,"--property=LoadState","--value"],
                               capture_output=True,timeout=3,check=True)
        require(state.stdout.strip() == b"not-found" and
                not (Path("/sys/fs/cgroup/system.slice")/unit).exists(),"stop_refused")


def exclusive(fd, name, raw, uid, gid, mode=0o600):
    require(type(name) is str and re.fullmatch(r"[a-z][a-z0-9.-]{0,79}",name),"leaf")
    member = os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,mode,dir_fd=fd)
    try:
        os.fchown(member,uid,gid)
        with os.fdopen(os.dup(member),"wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(member)


def tree_fd(path):
    """Pin every traversed directory; caller-controlled intermediate links refuse."""
    require(path.is_absolute(),"directory_path")
    fd = os.open("/",os.O_RDONLY|os.O_DIRECTORY)
    try:
        for name in path.parts[1:]:
            nxt = os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise


def capture(fd,name,cap):
    member = os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    try:
        info = os.fstat(member)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 <= info.st_size <= cap,"capture_member")
        with os.fdopen(os.dup(member),"rb") as stream:
            raw = stream.read(cap+1)
        require(len(raw) == info.st_size and identity(os.fstat(member)) == identity(info),"capture_changed")
        return raw
    finally:
        os.close(member)


def native(fd,name):
    # Kernel pseudo-files report size zero and are expected to change. They must
    # not use the stable regular-artifact reader or fabricate an empty counter.
    require(name in {"memory.max","memory.swap.max","memory.peak","memory.events","cgroup.events","cgroup.procs"},"counter_name")
    member = os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=fd)
    try:
        raw = os.read(member,65537)
        require(len(raw) <= 65536 and (len(raw) > 0 or name == "cgroup.procs"),"kernel_counter_size")
        return raw
    finally:
        os.close(member)


def unit_rss(fd):
    """Sample only current members of the exact owned cgroup, not observers."""
    members = native(fd,"cgroup.procs").splitlines()
    require(len(members) <= 32,"group_member_count")
    total = observed = 0
    for member in members:
        require(re.fullmatch(rb"[1-9][0-9]{0,9}",member),"group_member_pid")
        pid = int(member)
        try:
            text = Path(f"/proc/{pid}/status").read_text()
            # Recheck membership after the read: a disappeared PID is not counted.
            if member not in native(fd,"cgroup.procs").splitlines():
                continue
            rss = re.search(r"^VmRSS:\s+([0-9]+) kB$",text,re.M)
            if rss:
                total += int(rss[1])*1024
                observed += 1
        except FileNotFoundError:
            continue
    return total,observed


def clear_held_inputs(custody_fd, inputs_fd, expected):
    """Remove declared copies only, using pinned directories after extinction."""
    require(set(os.listdir(inputs_fd)) == set(expected),"held_unknown_member")
    for name,body in expected.items():
        require(capture(inputs_fd,name,MAX_PACKET) == body,"held_changed")
    current = os.stat("inputs",dir_fd=custody_fd,follow_symlinks=False)
    require(identity(current) == identity(os.fstat(inputs_fd)),"held_directory_changed")
    for name in expected:
        os.unlink(name,dir_fd=inputs_fd)
    os.fsync(inputs_fd)
    os.rmdir("inputs",dir_fd=custody_fd)
    os.fsync(custody_fd)


class CancellationFrame:
    """Bounded pipe protocol; fragmented writes are not lost."""
    def __init__(self):
        self.buffer = b""

    def feed(self, part):
        require(type(part) is bytes,"cancel_frame")
        if not part:
            return "caller_eof"
        self.buffer += part
        require(len(self.buffer) <= 7 and b"CANCEL\n".startswith(self.buffer),"cancel_frame")
        return "owner_cancel" if self.buffer == b"CANCEL\n" else None


def drain_owned_unit(unit, timeout=5):
    """Stop and prove the exact manager group empty; never signal numeric PIDs."""
    require(re.fullmatch(r"geophysics-profile-[a-f0-9-]{36}\.service",unit),"guardian_unit")
    stop(unit)
    deadline = time.monotonic()+timeout
    while True:
        terminal = show(unit)
        group = terminal.get("ControlGroup","")
        require(group in ("","/system.slice/"+unit),"stop_group")
        # Empty manager properties are not evidence that the kernel group is
        # gone. Independently inspect the deterministic owned path every time.
        owned_path = Path("/sys/fs/cgroup/system.slice")/unit
        group_exists = owned_path.exists()
        events = None
        empty = not group_exists
        if group_exists:
            fd = tree_fd(owned_path)
            try:
                events = native(fd,"cgroup.events").decode("ascii")
                empty = "populated 0" in events
            finally:
                os.close(fd)
        if terminal.get("MainPID") == "0" and empty:
            return terminal,events,not group_exists
        require(time.monotonic()<deadline,"stop_extinction_unproved")
        time.sleep(.02)


def guardian_frame(buffer, part):
    """Completion is a byte stream too; EOF never means successful science."""
    require(type(buffer) is bytes and type(part) is bytes,"guardian_frame")
    if not part:
        return buffer,"caller_dead"
    buffer += part
    require(len(buffer) <= 5 and b"DONE\n".startswith(buffer),"guardian_frame")
    return buffer,"complete" if buffer == b"DONE\n" else None


def scope_transport(scope,pidfd,wall,configuration):
    """One fixed descriptor-bearing manager call, never a public D-Bus port."""
    import ctypes as c
    require(re.fullmatch(r"geophysics-profile-guardian-[a-f0-9-]{36}\.scope",scope) and
            type(pidfd) is int and pidfd >= 3 and type(wall) is int and 1 <= wall <= 600,"guardian_transport_input")
    library_path = Path(configuration["systemd_library"])
    require(sha(root_regular(library_path,8*1024**2)) == configuration["systemd_library_sha256"],"manager_library_changed")
    library = c.CDLL(str(library_path))
    ptr = c.c_void_p
    signatures = {
        "sd_bus_open_system":([c.POINTER(ptr)],c.c_int),
        "sd_bus_message_new_method_call":([ptr,c.POINTER(ptr),c.c_char_p,c.c_char_p,c.c_char_p,c.c_char_p],c.c_int),
        "sd_bus_message_append_basic":([ptr,c.c_char,ptr],c.c_int),
        "sd_bus_message_open_container":([ptr,c.c_char,c.c_char_p],c.c_int),
        "sd_bus_message_close_container":([ptr],c.c_int),
        "sd_bus_call":([ptr,ptr,c.c_uint64,ptr,c.POINTER(ptr)],c.c_int),
        "sd_bus_message_read_basic":([ptr,c.c_char,ptr],c.c_int),
        "sd_bus_message_unref":([ptr],ptr),
        "sd_bus_close":([ptr],None),
        "sd_bus_unref":([ptr],ptr),
    }
    for name,(arguments,result) in signatures.items():
        function = getattr(library,name)
        function.argtypes,function.restype = arguments,result
    bus,message,reply = ptr(),ptr(),ptr()

    def checked(name,*arguments):
        result = getattr(library,name)(*arguments)
        require(result >= 0,"guardian_bus_call")
        return result

    def basic(kind,value):
        if kind == b"s":
            item = c.c_char_p(value.encode("ascii"))
            pointer = c.cast(item,ptr)
        else:
            item = c.c_int(value) if kind == b"h" else c.c_uint64(value)
            pointer = c.cast(c.byref(item),ptr)
        checked("sd_bus_message_append_basic",message,kind,pointer)

    def opened(kind,signature):
        checked("sd_bus_message_open_container",message,kind,signature)

    def closed():
        checked("sd_bus_message_close_container",message)

    try:
        checked("sd_bus_open_system",c.byref(bus))
        checked("sd_bus_message_new_method_call",bus,c.byref(message),b"org.freedesktop.systemd1",
                b"/org/freedesktop/systemd1",b"org.freedesktop.systemd1.Manager",b"StartTransientUnit")
        basic(b"s",scope)
        basic(b"s","fail")
        opened(b"a",b"(sv)")
        for name,kind,value in (("PIDFDs",b"ah",pidfd),("MemoryMax",b"t",128*1024**2),
                                ("TasksMax",b"t",16),("RuntimeMaxUSec",b"t",(wall+30)*1000000),
                                ("Slice",b"s","system.slice")):
            opened(b"r",b"sv")
            basic(b"s",name)
            opened(b"v",kind)
            if kind == b"ah":
                opened(b"a",b"h")
                basic(b"h",value)  # libsystemd duplicates/transfers the kernel FD.
                closed()
            else:
                basic(kind,value)
            closed()
            closed()
        closed()
        opened(b"a",b"(sa(sv))")
        closed()
        checked("sd_bus_call",bus,message,5000000,None,c.byref(reply))
        result = c.c_char_p()
        require(checked("sd_bus_message_read_basic",reply,b"o",c.byref(result)) > 0 and
                result.value is not None and re.fullmatch(rb"/org/freedesktop/systemd1/job/[0-9]{1,20}",result.value),"guardian_bus_reply")
        return result.value.decode("ascii")
    finally:
        for value in (reply,message):
            if value:
                library.sd_bus_message_unref(value)
        if bus:
            library.sd_bus_close(bus)
            library.sd_bus_unref(bus)


def enroll_guardian(scope,pid,pidfd,wall,configuration):
    """Fixed manager operation for an owned unreaped root fork, not public IPC."""
    require(re.fullmatch(r"geophysics-profile-guardian-[a-f0-9-]{36}\.scope",scope),"guardian_scope")
    require(type(pid) is int and pid > 1 and type(wall) is int and 1 <= wall <= 600,"guardian_scope_limits")
    absent = subprocess.run(["/usr/bin/systemctl","show",scope,"--property=LoadState","--value"],capture_output=True,timeout=3,check=True)
    require(absent.stdout.strip() == b"not-found","guardian_scope_present")
    job_path = scope_transport(scope,pidfd,wall,configuration)
    deadline = time.monotonic()+3
    expected = "/system.slice/"+scope
    while True:
        properties = ("ActiveState","ControlGroup","MemoryMax","TasksMax")
        state = subprocess.run(["/usr/bin/systemctl","show",scope,*["--property="+key for key in properties]],capture_output=True,timeout=3,check=True)
        require(len(state.stdout) <= 4096,"guardian_manager_response")
        observed = dict(line.split("=",1) for line in state.stdout.decode("ascii").splitlines())
        group = Path(f"/proc/{pid}/cgroup").read_text()
        if observed.get("ActiveState") == "active" and observed.get("ControlGroup") == expected and group == "0::"+expected+"\n":
            # systemctl formats durations for humans (e.g. 10min 30s). Read the
            # typed manager value rather than accepting/rejecting display text.
            object_path = "/org/freedesktop/systemd1/unit/"+"".join(
                letter if letter.isalnum() else "_"+format(ord(letter),"02x") for letter in scope)
            duration = subprocess.run(["/usr/bin/busctl","--timeout=3s","get-property",
                "org.freedesktop.systemd1",object_path,"org.freedesktop.systemd1.Scope","RuntimeMaxUSec"],
                capture_output=True,timeout=4,check=True)
            require(observed.get("MemoryMax") == str(128*1024**2) and observed.get("TasksMax") == "16"
                    and duration.stdout.strip() == ("t "+str((wall+30)*1000000)).encode("ascii"),"guardian_scope_readback")
            return dict(scope=scope,group=expected,memory_limit_bytes=128*1024**2,tasks_max=16,
                        wall_limit_seconds=wall+30,identity_transport="PIDFDs/ah",manager_job=job_path)
        require(time.monotonic()<deadline,"guardian_scope_membership")
        time.sleep(.02)


def _guardian_child(unit,parent_fd,control_read,ready_write):
    # Do not retain SQLite/custody/lock/stdin descriptors in the guardian.
    for name in os.listdir("/proc/self/fd"):
        fd = int(name)
        if fd not in (parent_fd,control_read,ready_write):
            try:
                os.close(fd)
            except OSError:
                pass
    buffer = b""
    normal = False
    try:
        os.write(ready_write,b"READY\n")
        os.close(ready_write)
        while True:
            ready,_,_ = select.select([parent_fd,control_read],[],[],1)
            if parent_fd in ready:
                break
            if control_read in ready:
                buffer,outcome = guardian_frame(buffer,os.read(control_read,1024))
                if outcome == "complete":
                    drain_owned_unit(unit)
                    normal = True
                    break
                if outcome == "caller_dead":
                    break
    except BaseException:
        normal = False
    if normal:
        os._exit(0)
    # Science is manager-bound to this scope. Exiting the scope also makes an
    # interrupted, later resumed submission fail its BindsTo/After dependency.
    # Actual delayed-client and caller-cgroup-stop tests must prove that policy.
    deadline = time.monotonic()+15
    while time.monotonic()<deadline:
        try:
            drain_owned_unit(unit)
        except BaseException:
            pass
        time.sleep(.1)
    os._exit(2)


def start_guardian(unit,scope,wall,configuration):
    """Root guardian, pre-fork launcher pidfd and unreaped own-child identity."""
    require(os.geteuid() == 0,"guardian_privilege")
    descriptors = {}
    pid = None

    def close_slot(key):
        fd = descriptors.pop(key,None)
        if fd is not None:
            os.close(fd)

    try:
        descriptors["parent"] = os.pidfd_open(os.getpid())
        descriptors["control_read"],descriptors["control_write"] = os.pipe()
        descriptors["ready_read"],descriptors["ready_write"] = os.pipe()
        pid = os.fork()
        if pid == 0:
            try:
                _guardian_child(unit,descriptors["parent"],descriptors["control_read"],descriptors["ready_write"])
            finally:
                os._exit(2)
        for key in ("parent","control_read","ready_write"):
            close_slot(key)
        descriptors["child"] = os.pidfd_open(pid)
        child_fd,ready_read = descriptors["child"],descriptors["ready_read"]
        ready,_,_ = select.select([ready_read,child_fd],[],[],3)
        require(ready_read in ready and child_fd not in ready
                and os.read(ready_read,7) == b"READY\n","guardian_not_ready")
        scope_receipt = enroll_guardian(scope,pid,child_fd,wall,configuration)
        require(not select.select([child_fd],[],[],0)[0],"guardian_died_during_enrollment")
        close_slot("ready_read")
        return pid,descriptors.pop("child"),descriptors.pop("control_write"),scope_receipt
    except BaseException:
        close_slot("control_write")
        if pid is not None and pid > 0:
            # Before scientific submission, kill/reap only this own unreaped
            # fork. Even if pidfd acquisition failed its PID cannot recycle.
            try:
                if "child" in descriptors:
                    signal.pidfd_send_signal(descriptors["child"],signal.SIGKILL)
                else:
                    os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid,0)
        raise
    finally:
        for key in tuple(descriptors):
            close_slot(key)


def custody_budget(plans, receipt_sizes, new_bytes):
    """Portable bookkeeping only; actual directory custody is checked below."""
    require(type(new_bytes) is int and 0 < new_bytes <= 3*1024**2,"custody_new_bytes")
    require(len(plans) < 4 and all(type(v) is int and 0 < v <= 3*1024**2 for v in plans),"custody_job_cap")
    require(sum(plans)+new_bytes <= 16*1024**2,"custody_copy_cap")
    require(len(receipt_sizes) < 256 and all(type(v) is int and 0 < v <= 65536 for v in receipt_sizes),"custody_receipt_cap")


def prepare_custody_plan(root_fd,module,packet,launch):
    """Exclusive immutable intent BEFORE mkdir/copies; unknown debt refuses."""
    names = set(os.listdir(root_fd))
    planned,receipts,directories = {},[],set()
    for name in names:
        match = re.fullmatch(r"([a-f0-9-]{36})(\.plan\.json|\.receipt\.json|\.recovery-intent\.json|\.recovery\.json|\.custody-intent\.json|\.custody\.json|\.incomplete-recovery-intent\.json|\.incomplete-recovery\.json)?",name)
        require(match is not None,"custody_unknown_name")
        identifier = module.uuid(match[1])
        info = os.stat(name,dir_fd=root_fd,follow_symlinks=False)
        require(info.st_uid == 0 and not info.st_mode & 0o022,"custody_changed_owner")
        if match[2] is None:
            require(stat.S_ISDIR(info.st_mode),"custody_directory_type")
            directories.add(identifier)
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,"custody_record_type")
            record = decode(capture(root_fd,name,65536),65536)
            require(record["job_id"] == identifier,"custody_record_identity")
            if match[2] == ".plan.json":
                require(set(record) == {"schema","job_id","held_bytes","request_sha256","raw_sha256","dataset_sha256","invocation_sha256"}
                        and record["schema"] == "geophysics.profile-linux-custody-plan/v1","custody_plan_schema")
                for key in ("request_sha256","raw_sha256","dataset_sha256","invocation_sha256"):
                    module.sha(record[key])
                planned[identifier] = record["held_bytes"]
            elif match[2] == ".receipt.json":
                require(record["schema"] == "geophysics.profile-linux-execution/v1","custody_receipt_schema")
                receipts.append(info.st_size)
            elif match[2] in (".recovery-intent.json", ".recovery.json"):
                expected_schema = "geophysics.profile-linux-recovery-intent/v1" if match[2] == ".recovery-intent.json" else "geophysics.profile-linux-recovery/v1"
                require(record["schema"] == expected_schema,"custody_recovery_schema")
                receipts.append(info.st_size)
            else:
                require(not info.st_mode & 0o222, "custody_mutable_authority")
                if match[2] == ".custody-intent.json":
                    module.validate_custody_authority(record)
                elif match[2] == ".custody.json":
                    authority = decode(capture(root_fd,identifier+".custody-intent.json",65536),65536)
                    module.validate_custody_manifest(record,authority)
                elif match[2] == ".incomplete-recovery.json":
                    module.validate_incomplete_recovery(record)
                else:
                    validate_incomplete_intent(module,record,identifier)
                receipts.append(info.st_size)
    require(directories <= set(planned),"custody_unplanned_directory")
    new_bytes = packet["raw"]["byte_count"]+packet["dataset"]["byte_count"]
    custody_budget(list(planned.values()),receipts,new_bytes)
    # Count existing plans too. Reserve a new plan, authority/manifest, execution
    # receipt and both recovery journals within the unchanged record ceiling.
    require(len(receipts)+len(planned)+6 <= 256, "custody_receipt_cap")
    plan = dict(schema="geophysics.profile-linux-custody-plan/v1",job_id=packet["job"]["id"],
                held_bytes=new_bytes,request_sha256=packet["job"]["request_sha256"],
                raw_sha256=packet["raw"]["sha256"],dataset_sha256=packet["dataset"]["sha256"],
                invocation_sha256=sha(module.canonical(launch)))
    name = packet["job"]["id"]+".plan.json"
    # UUID-based record names exceed the ordinary result leaf policy, but remain
    # constructed only from validated canonical UUID and literal suffixes.
    fd = os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=root_fd)
    try:
        body = module.canonical(plan)
        with os.fdopen(os.dup(fd),"wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    os.fsync(root_fd)
    return plan


def finish_custody(root_fd,custody_fd,identifier,plan,receipt,module):
    """Bounded root receipt and declared empty cleanup; no recursive deletion."""
    current_plan = capture(root_fd,identifier+".plan.json",65536)
    require(current_plan == module.canonical(plan),"custody_plan_changed")
    body = module.canonical(receipt)
    require(len(body) <= 65536,"custody_receipt_size")
    custody_record_capacity(root_fd)
    fd = os.open(identifier+".receipt.json",os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=root_fd)
    try:
        with os.fdopen(os.dup(fd),"wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    os.fsync(root_fd)
    if (receipt["failure"] is None and receipt["extinction"] == "proved"
            and receipt["held_inputs_state"] == "declared_copies_removed"
            and receipt["guardian_status"] == "complete"):
        require(set(os.listdir(custody_fd)) == {"scratch"},"custody_unknown_member")
        scratch_fd = os.open("scratch",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=custody_fd)
        try:
            info = os.fstat(scratch_fd)
            require(info.st_uid == 0 and not os.listdir(scratch_fd),"custody_scratch_debt")
        finally:
            os.close(scratch_fd)
        require(os.stat(identifier,dir_fd=root_fd,follow_symlinks=False).st_ino == os.fstat(custody_fd).st_ino,"custody_directory_changed")
        os.rmdir("scratch",dir_fd=custody_fd)
        os.rmdir(identifier,dir_fd=root_fd)
        os.unlink(identifier+".plan.json",dir_fd=root_fd)
        os.fsync(root_fd)


def supervisor_lock():
    import fcntl
    lock_path = Path("/run/fasl-geophysics-profile-launch.lock")
    lock = os.open(lock_path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    info = os.fstat(lock)
    require(info.st_uid == 0 and info.st_nlink == 1 and stat.S_ISREG(info.st_mode) and not info.st_mode & 0o077,"supervisor_lock")
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BaseException:
        os.close(lock)
        raise
    return lock


def custody_directory(configuration):
    custody_path = Path(configuration["custody_root"])
    for ancestor in (custody_path,*custody_path.parents):
        ancestor_info = ancestor.lstat()
        require(stat.S_ISDIR(ancestor_info.st_mode) and ancestor_info.st_uid == 0 and
                not ancestor_info.st_mode & 0o022,"custody_ancestor")
    fd = tree_fd(custody_path)
    info = os.fstat(fd)
    if not (info.st_uid == 0 and info.st_gid == configuration["gid"] and
            not info.st_mode & 0o022 and info.st_mode & 0o050 == 0o050):
        os.close(fd)
        require(False,"custody_parent")
    return fd


def execute(configuration,module,identifier):
    """Actual host path, deliberately distinct from constructor unit tests."""
    lock = supervisor_lock()
    packet = nonroot_query(configuration,identifier,module)
    launch = module.construct_launch(configuration,packet["job"],packet["dataset"],packet["raw"],packet["origin"])
    uid,gid = configuration["uid"],configuration["gid"]
    stage_fd = tree_fd(Path(launch["host_stage"]))
    require(os.fstat(stage_fd).st_uid == uid,"stage_owner")
    custody_root = custody_directory(configuration)
    plan = prepare_custody_plan(custody_root,module,packet,launch)
    stage_info = os.fstat(stage_fd)
    authority = module.custody_authority(configuration,packet,dict(device=stage_info.st_dev,inode=stage_info.st_ino))
    require(authority["plan_sha256"] == sha(module.canonical(plan)),"custody_plan_changed")
    custody_record(custody_root,identifier+".custody-intent.json",module.canonical(authority),gid)
    os.mkdir(identifier,0o750,dir_fd=custody_root)
    custody_fd = os.open(identifier,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=custody_root)
    os.fchown(custody_fd,0,gid)
    os.mkdir("scratch",0o700,dir_fd=custody_fd)
    inputs_fd = mounted_fd = group_fd = pid_fd = None
    started = time.monotonic()
    stopped = None
    peak_rss = peak_memory = samples = memory_reads = 0
    tree_peak = tree_samples = scratch_peak = scratch_samples = 0
    unit_cpu = None
    terminal = {}
    retained = {}
    failure = None
    launched = False
    group_removed = False
    memory_events = cgroup_events = None
    held_bodies = {}
    held_identities = {}
    held_state = "retained_unverified"
    originals_reverified = False
    extinction = "unproved"
    cancel_frame = CancellationFrame()
    guardian_pid = guardian_fd = guardian_control = None
    guardian_status = "not_started"
    guardian_scope_receipt = None
    prelaunch_phase = "stage_check"
    try:
        require(os.listdir(stage_fd) in ([],["stderr.txt"]),"unknown_host_stage")
        prelaunch_phase = "input_copy"
        os.mkdir("inputs",0o750,dir_fd=custody_fd)
        inputs_fd = os.open("inputs",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=custody_fd)
        os.fchown(inputs_fd,0,gid)
        for name,encoded in packet["bodies"].items():
            raw = base64.b64decode(encoded,validate=True)
            record = packet["raw"] if name == "original" else packet["dataset"]
            require(len(raw) == record["byte_count"] and sha(raw) == record["sha256"],"held_identity")
            exclusive(inputs_fd,name,raw,0,gid,0o440)
            held_bodies[name] = raw
        held_identities = {}
        for name,body in held_bodies.items():
            info = os.stat(name,dir_fd=inputs_fd,follow_symlinks=False)
            held_identities[name] = dict(device=info.st_dev,inode=info.st_ino,bytes=len(body),sha256=sha(body))
        wrapper = dict(command=launch["command"],environment=launch["environment"],stderr=launch["stage"]+"/stderr.txt",
                       inputs=held_identities)
        prelaunch_phase = "launch_record"
        held_bodies["launch.json"] = module.canonical(wrapper)
        exclusive(inputs_fd,"launch.json",held_bodies["launch.json"],0,gid,0o440)
        prelaunch_phase = "custody_persist"
        persist_custody(custody_root,custody_fd,inputs_fd,module,authority,gid)
        unit = launch["unit"]
        prelaunch_phase = "unit_check"
        absent = subprocess.run(["/usr/bin/systemctl","show",unit,"--property=LoadState","--value"],capture_output=True,timeout=3,check=True)
        require(absent.stdout.strip() == b"not-found","unit_already_present")
        prelaunch_phase = "cancel_check"
        readable,_,_ = select.select([0],[],[],0)
        if readable:
            stopped = cancel_frame.feed(os.read(0,1024))
            require(stopped is None,"cancelled_before_launch")
        prelaunch_phase = "guardian_start"
        guardian_pid,guardian_fd,guardian_control,guardian_scope_receipt = start_guardian(unit,launch["guardian_scope"],packet["job"]["preflight"]["wall_limit_seconds"],configuration)
        guardian_status = "ready"
        command = ["/usr/bin/systemd-run","--quiet","--unit="+unit,
                   *["--property="+p for p in launch["properties"]],configuration["python"],"-I","-B",
                   configuration["source_root"]+"/scripts/profile_linux_child.py",launch["held"]+"/launch.json"]
        # Manager acceptance may precede a timed-out/nonzero client response.
        # Every attempted exact unit must be independently stopped and drained.
        prelaunch_phase = "systemd_submit"
        launched = True
        subprocess.run(command,capture_output=True,timeout=10,check=True)
        group_path = None
        while True:
            require(not select.select([guardian_fd],[],[],0)[0],"guardian_died")
            terminal = show(unit)
            pid = int(terminal["MainPID"])
            if pid and mounted_fd is None:
                try:
                    pid_fd = os.pidfd_open(pid)
                    require(int(show(unit)["MainPID"]) == pid,"manager_pid_changed")
                    status = Path(f"/proc/{pid}/status").read_text()
                    require(re.search(rf"Uid:\s+{uid}\s+{uid}\s+{uid}\s+{uid}",status),"child_uid")
                    require(re.search(rf"Gid:\s+{gid}\s+{gid}\s+{gid}\s+{gid}",status),"child_gid")
                    require(re.search(r"NoNewPrivs:\s+1",status) and all(int(re.search(rf"^{key}:\s*(.*?)$",status,re.M).group(1),16) == 0 for key in ("CapInh","CapPrm","CapEff","CapBnd","CapAmb")),"child_security")
                    require(os.readlink(f"/proc/{pid}/cwd") == launch["stage"],"child_cwd")
                    observed_fd = os.open(f"/proc/{pid}/cwd",os.O_RDONLY|os.O_DIRECTORY)
                    capacity = os.fstatvfs(observed_fd)
                    if capacity.f_blocks*capacity.f_frsize != packet["job"]["preflight"]["scratch_limit_bytes"]:
                        os.close(observed_fd)
                        os.close(pid_fd)
                        pid_fd = None
                    else:
                        mounted_fd = observed_fd
                        require(terminal["ControlGroup"] == "/system.slice/"+unit,"unit_group")
                        group_path = Path("/sys/fs/cgroup"+terminal["ControlGroup"])
                        group_fd = tree_fd(group_path)
                except FileNotFoundError:
                    if pid_fd is not None:
                        os.close(pid_fd)
                        pid_fd = None
            if group_fd is not None:
                try:
                    require(native(group_fd,"memory.max").strip() == str(packet["job"]["preflight"]["memory_limit_bytes"]).encode(),"kernel_memory_limit")
                    require(native(group_fd,"memory.swap.max").strip() == b"0","kernel_swap_limit")
                    peak_memory = max(peak_memory,int(native(group_fd,"memory.peak")))
                    memory_events = native(group_fd,"memory.events").decode("ascii")
                    cgroup_events = native(group_fd,"cgroup.events").decode("ascii")
                    memory_reads += 1
                    rss,observed = unit_rss(group_fd)
                    if observed:
                        tree_peak = max(tree_peak,rss)
                        tree_samples += 1
                except FileNotFoundError:
                    require(not group_path.exists(),"group_observation_lost")
                    group_removed = True
            if mounted_fd is not None:
                used = scratch_allocation(mounted_fd,packet["job"]["preflight"]["scratch_limit_bytes"])
                scratch_peak = max(scratch_peak,used)
                scratch_samples += 1
            if pid:
                try:
                    status = Path(f"/proc/{pid}/status").read_text()
                    rss = re.search(r"^VmRSS:\s+([0-9]+) kB$",status,re.M)
                    if rss:
                        peak_rss = max(peak_rss,int(rss[1])*1024)
                        samples += 1
                except FileNotFoundError:
                    pass
            readable,_,_ = select.select([0],[],[],0)
            if readable and stopped is None:
                stopped = cancel_frame.feed(os.read(0,1024))
                if stopped:
                    stop(unit)
            if not pid and terminal["SubState"] in ("exited","failed","dead"):
                # MainPID zero alone does not prove descendant extinction.
                if group_removed or cgroup_events is not None and "populated 0" in cgroup_events:
                    break
            require(time.monotonic()-started <= packet["job"]["preflight"]["wall_limit_seconds"]+15,"manager_timeout")
            time.sleep(.02)
        require(terminal["MainPID"] == "0" and (group_removed or cgroup_events is not None and "populated 0" in cgroup_events),"extinction_unproved")
        extinction = "proved"
        require(mounted_fd is not None and samples > 0 and memory_reads > 0,"resource_observation_missing")
        if stopped is None and terminal.get("Result") == "success" and terminal.get("ExecMainStatus") == "0":
            unit_cpu = final_unit_cpu(unit)
        elif terminal.get("SubState") == "failed":
            # Preserve a failed unit's final CPU when retained by systemd.
            # Missing telemetry must not replace the original failure outcome.
            try:
                unit_cpu = final_unit_cpu(unit)
            except (ValueError,OSError,subprocess.SubprocessError,UnicodeError):
                pass
        require(set(os.listdir(mounted_fd)) <= {"result.json","stderr.txt",".pygimli-config",".matplotlib"},"unknown_mounted_stage")
        # Re-read under the nonroot identity; root must never open uploaded files.
        # Cancellation or changed relations leave copies as explicit retained debt.
        if stopped is None and terminal.get("ExecMainStatus") == "0":
            fresh = nonroot_query(configuration,identifier,module)
            require(module.canonical(fresh) == module.canonical(packet),"originals_changed_after_compute")
            originals_reverified = True
        current_stage = tree_fd(Path(launch["host_stage"]))
        try:
            require(identity(os.fstat(current_stage)) == identity(os.fstat(stage_fd)),"host_stage_changed")
        finally:
            os.close(current_stage)
        for name,cap in (("result.json",MAX_CAPTURE),("stderr.txt",MAX_CAPTURE)):
            try:
                content = capture(mounted_fd,name,cap)
            except FileNotFoundError:
                continue
            retained[name] = dict(bytes=len(content),sha256=sha(content))
            # stderr may already be the worker's empty opened file. Do not
            # overwrite it or publish partial diagnostics as a successful result.
            target = "linux-stderr.txt" if name == "stderr.txt" else name
            exclusive(stage_fd,target,content,uid,gid)
        if originals_reverified:
            clear_held_inputs(custody_fd,inputs_fd,held_bodies)
            held_state = "declared_copies_removed"
    except BaseException as error:
        failure = (prelaunch_failure(prelaunch_phase,error) if not launched else
                   type(error).__name__)  # Never private input or arbitrary exception text.
    finally:
        if launched:
            try:
                terminal,cgroup_events,group_removed = drain_owned_unit(launch["unit"])
                extinction = "proved"
            except BaseException:
                failure = "owned_stop_failed"
                extinction = "unproved_retained_debt"
        if guardian_control is not None:
            try:
                if extinction == "proved":
                    os.write(guardian_control,b"DONE\n")
                os.close(guardian_control)
                guardian_control = None
                ready,_,_ = select.select([guardian_fd],[],[],20)
                require(bool(ready),"guardian_timeout")
                _,status = os.waitpid(guardian_pid,0)
                guardian_status = "complete" if os.waitstatus_to_exitcode(status) == 0 else "stopped_after_failure"
                require(guardian_status == "complete","guardian_failed")
            except BaseException:
                failure = "guardian_failed"
                guardian_status = "failed_retained_debt"
        receipt = dict(schema="geophysics.profile-linux-execution/v1",job_id=identifier,
                       request_sha256=packet["job"]["request_sha256"],dataset_sha256=packet["dataset"]["sha256"],
                       raw_sha256=packet["raw"]["sha256"],environment_sha256=configuration["environment_sha256"],
                       unit=launch["unit"],terminal=terminal,stop_reason=stopped,failure=failure,
                       launch_attempted=launched,extinction=extinction,
                       guardian_status=guardian_status,
                       guardian_scope=guardian_scope_receipt,
                       invocation_sha256=sha(module.canonical(launch)),source_hashes=configuration["source_hashes"],
                       configuration_sha256=sha(module.canonical(configuration)),python_sha256=configuration["python_sha256"],
                       mounted_input_identities=held_identities if held_bodies else None,
                       retained_stage_identity=dict(device=os.fstat(stage_fd).st_dev,inode=os.fstat(stage_fd).st_ino),
                       wall_seconds=time.monotonic()-started,resources=dict(sampled_root_rss_peak_bytes=peak_rss if samples else None,
                       rss_samples=samples,kernel_memcg_peak_bytes=peak_memory if memory_reads else None,
                       sampled_unit_rss_peak_bytes=tree_peak if tree_samples else None,unit_rss_samples=tree_samples,
                       memcg_reads=memory_reads,memory_events=memory_events,cgroup_events=cgroup_events,
                       exact_group_removed=group_removed,hard_writable_scratch_bytes=packet["job"]["preflight"]["scratch_limit_bytes"],
                       sampled_scratch_peak_bytes=scratch_peak if scratch_samples else None,scratch_samples=scratch_samples,
                       held_input_bytes=packet["raw"]["byte_count"]+packet["dataset"]["byte_count"]),retained=retained,
                       originals_reverified=originals_reverified,held_inputs_state=held_state,
                       cpu_accounting_admitted=False,host_admission=False)
        if unit_cpu is not None:
            receipt["resources"]["unit_cpu"] = unit_cpu
        try:
            # The installation keeps an independent bounded operational record;
            # worker cleanup cannot silently erase the supervision evidence.
            finish_custody(custody_root,custody_fd,identifier,plan,receipt,module)
            exclusive(stage_fd,"linux-execution.json",module.canonical(receipt),uid,gid)
        finally:
            for fd in (inputs_fd,mounted_fd,group_fd,pid_fd,guardian_fd,guardian_control,stage_fd,custody_fd,custody_root,lock):
                if fd is not None:
                    os.close(fd)
    print(module.canonical(receipt).decode(),flush=True)
    return 0 if failure is None and stopped is None and terminal.get("ExecMainStatus") == "0" else 2


def recovery_extinction(identifier):
    """Read-only fresh manager/kernel proof. Recovery never stops live work."""
    states = {}
    for unit in ("geophysics-profile-"+identifier+".service","geophysics-profile-guardian-"+identifier+".scope"):
        response = subprocess.run(["/usr/bin/systemctl","show",unit,"--no-pager",
            "--property=MainPID","--property=ActiveState","--property=SubState","--property=ControlGroup"],
            capture_output=True,timeout=3,check=True)
        require(len(response.stdout) <= 8192,"recovery_manager_response")
        state = dict(line.split("=",1) for line in response.stdout.decode("ascii").splitlines())
        group = "/system.slice/"+unit
        require(set(state) in ({"MainPID","ActiveState","SubState","ControlGroup"},{"ActiveState","SubState","ControlGroup"}) and
                ("MainPID" in state or unit.endswith(".scope")) and state.get("MainPID","0") == "0" and state.get("ActiveState") in ("inactive","failed") and
                state.get("SubState") in ("dead","failed","exited") and state.get("ControlGroup") in ("",group),"recovery_active_unit")
        path = Path("/sys/fs/cgroup"+group)
        if path.exists():
            fd = tree_fd(path)
            try:
                require("populated 0" in native(fd,"cgroup.events").decode("ascii").splitlines() and
                        not native(fd,"cgroup.procs").strip(),"recovery_populated_group")
            finally:
                os.close(fd)
        states[unit] = state
    return states


def root_record(fd,name,body):
    require(re.fullmatch(r"[a-f0-9-]{36}\.(recovery-intent|recovery)\.json",name) and 0 < len(body) <= 65536,"recovery_record")
    custody_record_capacity(fd)
    member = os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
    try:
        with os.fdopen(os.dup(member),"wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(member)
    os.fsync(fd)


def root_member(fd,name,cap):
    info = os.stat(name,dir_fd=fd,follow_symlinks=False)
    require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1 and not info.st_mode & 0o222,"recovery_member_owner")
    body = capture(fd,name,cap)
    return body,dict(device=info.st_dev,inode=info.st_ino,bytes=len(body),sha256=sha(body))


def validate_recovery_records(configuration,module,packet,plan,receipt):
    launch = module.construct_recorded_launch(configuration,packet["job"],packet["dataset"],packet["raw"],packet["origin"])
    expected = module.recorded_installation_binding(configuration,packet["job"],packet["dataset"],packet["raw"],packet["origin"])
    require(set(plan) == {"schema","job_id","held_bytes","request_sha256","raw_sha256","dataset_sha256","invocation_sha256"} and
            plan["schema"] == "geophysics.profile-linux-custody-plan/v1","recovery_plan")
    require(plan["job_id"] == packet["job"]["id"] == receipt["job_id"] and
            receipt["schema"] == "geophysics.profile-linux-execution/v1" and
            receipt["unit"] == launch["unit"],"recovery_identity")
    for key,value in (("request_sha256",packet["job"]["request_sha256"]),("raw_sha256",packet["raw"]["sha256"]),
                      ("dataset_sha256",packet["dataset"]["sha256"]),("invocation_sha256",expected["invocation_sha256"])):
        require(plan[key] == receipt[key] == value,"recovery_identity")
    require(plan["held_bytes"] == packet["raw"]["byte_count"]+packet["dataset"]["byte_count"] and
            all(receipt[key] == value for key,value in expected.items()),"recovery_installation")
    return launch,expected


def recover(configuration,module,identifier):
    """Exact known terminal debt only; no private original is read or removed."""
    lock = supervisor_lock()
    root_fd = custody_fd = inputs_fd = scratch_fd = None
    try:
        packet = nonroot_query(configuration,identifier,module,recovery=True)
        states = recovery_extinction(identifier)
        root_fd = custody_directory(configuration)
        receipt_body = capture(root_fd,identifier+".receipt.json",65536)
        receipt = decode(receipt_body,65536)
        intent_name,final_name = identifier+".recovery-intent.json",identifier+".recovery.json"
        names = set(os.listdir(root_fd))
        if intent_name in names:
            intent = decode(capture(root_fd,intent_name,65536),65536)
            require(intent["schema"] == "geophysics.profile-linux-recovery-intent/v1" and
                    intent["job_id"] == identifier and intent["receipt_sha256"] == sha(receipt_body),"recovery_intent_identity")
            plan = intent["plan"]
        elif identifier+".plan.json" not in names and identifier not in names:
            require(receipt["held_inputs_state"] == "declared_copies_removed" and receipt["extinction"] == "proved" and
                    receipt["guardian_status"] == "complete","recovery_unproved_root_absence")
            plan = dict(schema="geophysics.profile-linux-custody-plan/v1",job_id=identifier,
                held_bytes=packet["raw"]["byte_count"]+packet["dataset"]["byte_count"],
                request_sha256=packet["job"]["request_sha256"],raw_sha256=packet["raw"]["sha256"],
                dataset_sha256=packet["dataset"]["sha256"],invocation_sha256=receipt["invocation_sha256"])
        else:
            plan = decode(capture(root_fd,identifier+".plan.json",65536),65536)
        launch,installation = validate_recovery_records(configuration,module,packet,plan,receipt)
        if intent_name in names:
            require(intent["installation"] == installation,"recovery_intent_installation")
        if final_name in names:
            final = decode(capture(root_fd,final_name,65536),65536)
            require(identifier not in names and identifier+".plan.json" not in names and
                    final["intent_sha256"] == sha(module.canonical(intent)),"recovery_duplicate_debt")
            print(module.canonical(final).decode(),flush=True)
            return 0
        if identifier in names:
            custody_fd = os.open(identifier,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root_fd)
            info = os.fstat(custody_fd)
            directory = dict(device=info.st_dev,inode=info.st_ino)
            require(info.st_uid == 0 and not info.st_mode & 0o022,"recovery_directory_owner")
            members = set(os.listdir(custody_fd))
            require(members <= {"inputs","scratch"},"recovery_unknown_member")
            inventory,inputs_identity,scratch_identity = {},None,None
            if "inputs" in members:
                inputs_fd = os.open("inputs",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=custody_fd)
                info = os.fstat(inputs_fd)
                require(info.st_uid == 0 and not info.st_mode & 0o022,"recovery_inputs_owner")
                inputs_identity = dict(device=info.st_dev,inode=info.st_ino)
                current = set(os.listdir(inputs_fd))
                if intent_name not in names:
                    require(current == {"original","dataset.json","launch.json"},"recovery_incomplete_inputs")
                    bodies = {}
                    for name,cap in (("original",1000000),("dataset.json",2*1024**2),("launch.json",65536)):
                        bodies[name],inventory[name] = root_member(inputs_fd,name,cap)
                    require(inventory["original"] == receipt["mounted_input_identities"]["original"] and
                            inventory["dataset.json"] == receipt["mounted_input_identities"]["dataset.json"],"recovery_input_identity")
                    wrapper = decode(bodies["launch.json"],65536)
                    require(wrapper == dict(command=launch["command"],environment=launch["environment"],
                        stderr=launch["stage"]+"/stderr.txt",inputs=receipt["mounted_input_identities"]),"recovery_wrapper")
                else:
                    inventory = intent["members"]
                    require(current <= set(inventory) and inputs_identity == intent["inputs_identity"],"recovery_inputs_changed")
                    for name in current:
                        _,observed = root_member(inputs_fd,name,2*1024**2)
                        require(observed == inventory[name],"recovery_input_changed")
            elif intent_name not in names:
                require(receipt["held_inputs_state"] == "declared_copies_removed","recovery_unproved_inputs_absence")
            if "scratch" in members:
                scratch_fd = os.open("scratch",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=custody_fd)
                info = os.fstat(scratch_fd)
                require(info.st_uid == 0 and not info.st_mode & 0o022 and not os.listdir(scratch_fd),"recovery_scratch_debt")
                scratch_identity = dict(device=info.st_dev,inode=info.st_ino)
            elif intent_name not in names:
                require(False,"recovery_incomplete_scratch")
            if intent_name not in names:
                intent = dict(schema="geophysics.profile-linux-recovery-intent/v1",job_id=identifier,
                    receipt_sha256=sha(receipt_body),plan=plan,installation=installation,
                    directory_identity=directory,inputs_identity=inputs_identity,scratch_identity=scratch_identity,members=inventory)
                root_record(root_fd,intent_name,module.canonical(intent))
            else:
                require(directory == intent["directory_identity"] and
                        (scratch_identity is None or scratch_identity == intent["scratch_identity"]),"recovery_directory_changed")
            recovery_extinction(identifier)
            if inputs_fd is not None:
                for name in os.listdir(inputs_fd):
                    os.unlink(name,dir_fd=inputs_fd)
                os.fsync(inputs_fd)
                os.rmdir("inputs",dir_fd=custody_fd)
            if scratch_fd is not None:
                os.rmdir("scratch",dir_fd=custody_fd)
            os.fsync(custody_fd)
            require(os.stat(identifier,dir_fd=root_fd,follow_symlinks=False).st_ino == os.fstat(custody_fd).st_ino,"recovery_directory_changed")
            os.rmdir(identifier,dir_fd=root_fd)
            os.fsync(root_fd)
        else:
            if intent_name not in names:
                intent = dict(schema="geophysics.profile-linux-recovery-intent/v1",job_id=identifier,
                    receipt_sha256=sha(receipt_body),plan=plan,installation=installation,
                    directory_identity=None,inputs_identity=None,scratch_identity=None,members={})
                root_record(root_fd,intent_name,module.canonical(intent))
        if identifier+".plan.json" in names:
            require(capture(root_fd,identifier+".plan.json",65536) == module.canonical(plan),"recovery_plan_changed")
            os.unlink(identifier+".plan.json",dir_fd=root_fd)
            os.fsync(root_fd)
        final = dict(schema="geophysics.profile-linux-recovery/v1",job_id=identifier,
            receipt_sha256=sha(receipt_body),intent_sha256=sha(module.canonical(intent)),installation=installation,
            retained_stage_identity=receipt["retained_stage_identity"],terminal=states,known_root_copies_removed=True)
        root_record(root_fd,final_name,module.canonical(final))
        print(module.canonical(final).decode(),flush=True)
        return 0
    finally:
        for fd in (scratch_fd,inputs_fd,custody_fd,root_fd,lock):
            if fd is not None:
                os.close(fd)


def custody_record_capacity(fd):
    """All plans/authorities/receipts/journals count; no metadata exception."""
    names = os.listdir(fd)
    require(len(names) <= 260,"custody_receipt_cap")
    records = directories = 0
    for name in names:
        require(re.fullmatch(r"[a-f0-9-]{36}(\.(plan|receipt|recovery-intent|recovery|custody-intent|custody|incomplete-recovery-intent|incomplete-recovery)\.json)?",name),"custody_unknown_name")
        info = os.stat(name,dir_fd=fd,follow_symlinks=False)
        require(info.st_uid == 0 and not info.st_mode & 0o022,"custody_changed_owner")
        if stat.S_ISDIR(info.st_mode):
            require("." not in name,"custody_directory_type")
            directories += 1
        else:
            require("." in name and stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                    0 < info.st_size <= 65536,"custody_record_type")
            records += 1
    require(directories <= 4 and records+1 <= 256,"custody_receipt_cap")


def custody_record(fd,name,body,gid):
    """Separate immutable cleanup authority; never an execution receipt."""
    require(re.fullmatch(r"[a-f0-9-]{36}\.(custody-intent|custody|incomplete-recovery-intent|incomplete-recovery)\.json",name)
            and 0 < len(body) <= 65536,"custody_authority_record")
    custody_record_capacity(fd)
    member = os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o440,dir_fd=fd)
    try:
        os.fchown(member,0,gid)
        with os.fdopen(os.dup(member),"wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(member)
    os.fsync(fd)


def held_directory(fd,expected=None):
    info = os.fstat(fd)
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,"incomplete_directory_owner")
    observed = dict(device=info.st_dev,inode=info.st_ino)
    require(expected is None or observed == expected,"incomplete_directory_changed")
    return observed


def persist_custody(root_fd,custody_fd,inputs_fd,module,authority,gid):
    scratch_fd = os.open("scratch",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=custody_fd)
    try:
        require(not os.listdir(scratch_fd),"incomplete_scratch_debt")
        members = {}
        for name,cap in (("original",1000000),("dataset.json",2*1024**2),("launch.json",65536)):
            _,members[name] = root_member(inputs_fd,name,cap)
        require(set(os.listdir(inputs_fd)) == set(members),"incomplete_unknown_member")
        manifest = dict(schema="geophysics.profile-custody/v1",job_id=authority["job_id"],
            authority_sha256=sha(module.canonical(authority)),
            directories=dict(custody=held_directory(custody_fd),inputs=held_directory(inputs_fd),scratch=held_directory(scratch_fd)),
            members=members)
        module.validate_custody_manifest(manifest,authority)
        # Persist copied files and child directory entries before the authority
        # that declares their identities durable, then before science can start.
        os.fsync(inputs_fd)
        os.fsync(scratch_fd)
        os.fsync(custody_fd)
        custody_record(root_fd,authority["job_id"]+".custody.json",module.canonical(manifest),gid)
    finally:
        os.close(scratch_fd)


def incomplete_extinction(module,identifier):
    # First retain the existing independently checked manager/kernel barrier;
    # then sample both deterministic kernel paths again for explicit evidence.
    states = recovery_extinction(identifier)
    result = {}
    for unit,state in states.items():
        path = Path("/sys/fs/cgroup/system.slice/"+unit)
        try:
            path.lstat()
        except FileNotFoundError:
            kernel = "absent"
        else:
            fd = tree_fd(path)
            try:
                events = native(fd,"cgroup.events").decode("ascii").splitlines()
                require([line for line in events if line.startswith("populated ")] == ["populated 0"] and
                        not native(fd,"cgroup.procs").strip(),"incomplete_populated_group")
                kernel = "unpopulated_no_processes"
            finally:
                os.close(fd)
        result[unit] = dict(manager=state,kernel=dict(path=str(path),state=kernel))
    module.validate_incomplete_terminal(result,identifier)
    return result


def validate_incomplete_intent(module,value,identifier):
    module.fields(value,{"schema","job_id","authority_sha256","custody_sha256"})
    require(value["schema"] == "geophysics.profile-incomplete-recovery-intent/v1" and value["job_id"] == identifier,"incomplete_intent_identity")
    module.uuid(identifier)
    module.sha(value["authority_sha256"])
    module.sha(value["custody_sha256"])


def incomplete_authority(configuration,module,packet,authority,manifest):
    module.validate_custody_manifest(manifest,authority)
    require(packet["job"]["state"] in ("failed","cancelled") and
            authority["job_id"] == packet["job"]["id"] and
            authority["relation"] == module.custody_relation(packet),"incomplete_owned_relation")
    installation = module.recorded_installation_binding(configuration,packet["job"],packet["dataset"],packet["raw"],packet["origin"])
    require(authority["installation"] == installation,"incomplete_installation")
    require(authority == module.custody_authority(configuration,packet,authority["stage_identity"],recovery=True),"incomplete_authority_changed")
    for name,record in (("original",packet["raw"]),("dataset.json",packet["dataset"])):
        require(manifest["members"][name]["bytes"] == record["byte_count"],"incomplete_input_size")
    launch = module.construct_recorded_launch(configuration,packet["job"],packet["dataset"],packet["raw"],packet["origin"])
    wrapper = dict(command=launch["command"],environment=launch["environment"],stderr=launch["stage"]+"/stderr.txt",
        inputs={name:manifest["members"][name] for name in ("original","dataset.json")})
    wrapper_body = module.canonical(wrapper)
    require(manifest["members"]["launch.json"]["sha256"] == sha(wrapper_body) and
            manifest["members"]["launch.json"]["bytes"] == len(wrapper_body),"incomplete_wrapper")
    return installation


def recover_incomplete(configuration,module,identifier):
    """Missing-receipt cleanup only, using surviving prelaunch authority."""
    lock = supervisor_lock()
    root_fd = custody_fd = inputs_fd = scratch_fd = None
    try:
        packet = nonroot_query(configuration,identifier,module,recovery=True)
        incomplete_extinction(module,identifier)
        root_fd = custody_directory(configuration)
        names = set(os.listdir(root_fd))
        require(identifier+".receipt.json" not in names,"incomplete_execution_receipt_present")
        authority_body,_ = root_member(root_fd,identifier+".custody-intent.json",65536)
        custody_body,_ = root_member(root_fd,identifier+".custody.json",65536)
        authority,manifest = decode(authority_body,65536),decode(custody_body,65536)
        require(authority_body == module.canonical(authority) and custody_body == module.canonical(manifest),"incomplete_noncanonical")
        installation = incomplete_authority(configuration,module,packet,authority,manifest)
        intent_name,final_name = identifier+".incomplete-recovery-intent.json",identifier+".incomplete-recovery.json"
        intent = dict(schema="geophysics.profile-incomplete-recovery-intent/v1",job_id=identifier,
            authority_sha256=sha(authority_body),custody_sha256=sha(custody_body))
        if intent_name in names:
            old,_ = root_member(root_fd,intent_name,65536)
            require(old == module.canonical(intent),"incomplete_intent_changed")
        else:
            # A complete immutable manifest must still have its UUID and original
            # plan; absence before journalling is not cleanup authority.
            require(identifier in names and identifier+".plan.json" in names,"incomplete_unjournalled_absence")
        plan_name = identifier+".plan.json"
        if plan_name in names:
            plan_body = capture(root_fd,plan_name,65536)
            require(sha(plan_body) == authority["plan_sha256"],"incomplete_plan_changed")
        if final_name in names:
            final_body,_ = root_member(root_fd,final_name,65536)
            final = decode(final_body,65536)
            module.validate_incomplete_recovery(final)
            require(final_body == module.canonical(final) and identifier not in names and plan_name not in names and
                    final["job_id"] == identifier and final["authority_sha256"] == sha(authority_body) and
                    final["custody_sha256"] == sha(custody_body) and final["intent_sha256"] == sha(module.canonical(intent)) and
                    final["installation"] == installation and final["retained_stage_identity"] == authority["stage_identity"],"incomplete_final_changed")
            # Final bytes stay immutable; return a fresh separate terminal sample.
            final["terminal"] = incomplete_extinction(module,identifier)
            print(module.canonical(final).decode(),flush=True)
            return 0
        if identifier in names:
            custody_fd = os.open(identifier,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root_fd)
            held_directory(custody_fd,manifest["directories"]["custody"])
            children = set(os.listdir(custody_fd))
            require(children <= {"inputs","scratch"},"incomplete_unknown_member")
            if "inputs" in children:
                inputs_fd = os.open("inputs",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=custody_fd)
                held_directory(inputs_fd,manifest["directories"]["inputs"])
                current = set(os.listdir(inputs_fd))
                require(current <= set(manifest["members"]),"incomplete_unknown_member")
                for name in current:
                    _,observed = root_member(inputs_fd,name,manifest["members"][name]["bytes"])
                    require(observed == manifest["members"][name],"incomplete_member_changed")
            if "scratch" in children:
                scratch_fd = os.open("scratch",os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=custody_fd)
                held_directory(scratch_fd,manifest["directories"]["scratch"])
                require(not os.listdir(scratch_fd),"incomplete_scratch_debt")
            elif intent_name not in names:
                require(False,"incomplete_scratch_missing")
        if intent_name not in names:
            custody_record(root_fd,intent_name,module.canonical(intent),configuration["gid"])
        incomplete_extinction(module,identifier)
        if custody_fd is not None:
            require(held_directory(custody_fd) == manifest["directories"]["custody"] and
                    os.stat(identifier,dir_fd=root_fd,follow_symlinks=False).st_dev == os.fstat(custody_fd).st_dev and
                    os.stat(identifier,dir_fd=root_fd,follow_symlinks=False).st_ino == os.fstat(custody_fd).st_ino,"incomplete_directory_changed")
            # Recheck every member and anchored subdirectory immediately before
            # deletion; the immutable root parent and singleton exclude writers.
            for label,fd in (("inputs",inputs_fd),("scratch",scratch_fd)):
                if fd is not None:
                    info = os.stat(label,dir_fd=custody_fd,follow_symlinks=False)
                    require(dict(device=info.st_dev,inode=info.st_ino) == manifest["directories"][label],"incomplete_directory_changed")
            if inputs_fd is not None:
                current = set(os.listdir(inputs_fd))
                require(current <= set(manifest["members"]),"incomplete_unknown_member")
                for name in current:
                    _,observed = root_member(inputs_fd,name,manifest["members"][name]["bytes"])
                    require(observed == manifest["members"][name],"incomplete_member_changed")
                for name in current:
                    os.unlink(name,dir_fd=inputs_fd)
                os.fsync(inputs_fd)
                os.rmdir("inputs",dir_fd=custody_fd)
            if scratch_fd is not None:
                require(not os.listdir(scratch_fd),"incomplete_scratch_debt")
                os.rmdir("scratch",dir_fd=custody_fd)
            require(not os.listdir(custody_fd),"incomplete_unknown_member")
            os.fsync(custody_fd)
            os.rmdir(identifier,dir_fd=root_fd)
            os.fsync(root_fd)
        if plan_name in names:
            require(sha(capture(root_fd,plan_name,65536)) == authority["plan_sha256"],"incomplete_plan_changed")
            os.unlink(plan_name,dir_fd=root_fd)
            os.fsync(root_fd)
        final = dict(schema="geophysics.profile-incomplete-recovery/v1",job_id=identifier,
            authority_sha256=sha(authority_body),custody_sha256=sha(custody_body),intent_sha256=sha(module.canonical(intent)),
            installation=installation,retained_stage_identity=authority["stage_identity"],
            terminal=incomplete_extinction(module,identifier),execution_receipt="absent",known_root_copies_removed=True)
        module.validate_incomplete_recovery(final)
        custody_record(root_fd,final_name,module.canonical(final),configuration["gid"])
        print(module.canonical(final).decode(),flush=True)
        return 0
    finally:
        for fd in (scratch_fd,inputs_fd,custody_fd,root_fd,lock):
            if fd is not None:
                os.close(fd)


def main():
    candidate = len(sys.argv) == 3 and sys.argv[1] == "--candidate-v1"
    diagnostic = len(sys.argv) == 3 and sys.argv[1] == "--diagnostic-v1"
    diagnostic_v2 = len(sys.argv) == 3 and sys.argv[1] == "--diagnostic-v2"
    host_admission = len(sys.argv) == 3 and sys.argv[1] == "--host-admission-v1"
    host_control = len(sys.argv) == 3 and sys.argv[1] == "--host-control-v1"
    control_recover = len(sys.argv) == 3 and sys.argv[1] == "--host-control-recover-v1"
    control_incomplete = len(sys.argv) == 3 and sys.argv[1] == "--host-control-recover-incomplete-v1"
    host_control = host_control or control_recover or control_incomplete
    require(os.name == "posix" and os.geteuid() == 0 and
            (candidate or diagnostic or diagnostic_v2 or host_admission or host_control or len(sys.argv) == 2 or len(sys.argv) == 3 and sys.argv[1] in ("--recover","--recover-incomplete")),"supervisor_authority")
    options = dict(candidate=candidate,diagnostic=diagnostic,diagnostic_v2=diagnostic_v2)
    if host_admission:
        options["host_admission"] = True
    if host_control:
        options["host_control"] = True
    configuration,module = installation(**options)
    identifier = module.uuid(sys.argv[-1])
    caller = os.environ.get("SUDO_UID")
    require(caller is None or caller == str(configuration["uid"]),"caller_identity")
    if control_recover or control_incomplete:
        return recover_incomplete(configuration,module,identifier) if control_incomplete else recover(configuration,module,identifier)
    if len(sys.argv) == 3 and not (candidate or diagnostic or diagnostic_v2 or host_admission or host_control):
        return recover_incomplete(configuration,module,identifier) if sys.argv[1] == "--recover-incomplete" else recover(configuration,module,identifier)
    return execute(configuration,module,identifier)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,RecursionError,subprocess.SubprocessError):
        print('{"schema":"geophysics.profile-linux-refusal/v1","reason":"supervisor_refused"}',flush=True)
        raise SystemExit(2) from None
