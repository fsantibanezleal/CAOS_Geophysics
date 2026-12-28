"""Run one source-bound synthetic solver control on the host without production access."""
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

RUNTIME = Path("/opt/fasl-admission/geophysics-profile-python31316-20261008-i05/profile-env/bin/python")
RECEIPTS = Path("/var/lib/geophysics-deploy")
METHODS = {"ert_ohm", "traveltime_sgt"}
FILES = {"data-pipeline/ert.py", "data-pipeline/traveltime.py",
         "data-pipeline/profile_mesh.py", "data-pipeline/sources.py",
         "scripts/qualify_profile_dimension_boundary.py",
         "scripts/qualify_native_solver_memory.py"}


def require(condition):
    if not condition:
        raise ValueError("qualification_refused")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(root, manifest_sha, revision):
    require(re.fullmatch("[0-9a-f]{64}", manifest_sha) and re.fullmatch("[0-9a-f]{40}", revision))
    raw = (root / "manifest.json").read_bytes()
    require(digest(raw) == manifest_sha)
    manifest = json.loads(raw)
    require(manifest["revision"] == revision and set(manifest["files"]) == FILES)
    for name, sha in manifest["files"].items():
        path = root / name
        require(not path.is_symlink() and digest(path.read_bytes()) == sha)


def worker(root, method, revision):
    import resource
    # Native libraries write to stdout. Keep only the bounded JSON result.
    output = os.dup(1)
    with open(os.devnull, "wb") as null:
        os.dup2(null.fileno(), 1)
        os.dup2(null.fileno(), 2)
    start, cpu = time.monotonic(), time.process_time()
    result = {"status": "exception"}
    try:
        sys.path.insert(0, str(root / "data-pipeline"))
        spec = importlib.util.spec_from_file_location(
            "dimension_fixture", root / "scripts/qualify_profile_dimension_boundary.py")
        fixture = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixture)
        import ert
        import traveltime
        import pygimli as pg
        pg.setThreadCount(1)
        pg.utils.noCache(True)
        raw = fixture.fixture(method)
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="solver-") as tmp:
            path = Path(tmp) / ("fixture.ohm" if method == "ert_ohm" else "fixture.sgt")
            path.write_bytes(raw)
            args = {"source_sha256": digest(raw)}
            if method == "traveltime_sgt":
                args["validation_policy"] = "supplied-whole-shot/v1"
            report = (ert if method == "ert_ohm" else traveltime).run(path, **args)
            status = report.get("inverse_status")
            require(status in {"passed", "not-converged", "unverified", "ineligible", "not-run"})
            result = {"status": status, "input_sha256": digest(raw)}
    except Exception:
        pass
    result.update(revision=revision, method=method,
                  wall_seconds=round(time.monotonic()-start, 3),
                  cpu_seconds=round(time.process_time()-cpu, 3),
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    os.write(output, json.dumps(result, sort_keys=True).encode()+b"\n")
    os.close(output)


def controller(root, method, manifest_sha, revision):
    require(os.geteuid() == 0 and sys.flags.isolated and sys.dont_write_bytecode)
    require(method in METHODS and root == Path("/opt/fasl-admission/geophysics") / ("native-"+revision[:12]))
    bind(root, manifest_sha, revision)
    require(RUNTIME.is_file())
    receipt = RECEIPTS / ("native-solver-"+revision[:12]+"-"+method+".json")
    require(not receipt.exists())
    memory = next(int(line.split()[1])*1024 for line in Path("/proc/meminfo").read_text().splitlines()
                  if line.startswith("MemAvailable:"))
    require(memory >= 3*1024**3)
    unit = "geophysics-native-"+revision[:12]+"-"+method
    cmd = ["/usr/bin/systemd-run", "--quiet", "--wait", "--pipe", "--unit="+unit,
           "--property=DynamicUser=yes", "--property=PrivateNetwork=yes",
           "--property=PrivateDevices=yes", "--property=ProtectSystem=strict",
           "--property=ProtectHome=yes", "--property=NoNewPrivileges=yes",
           "--property=TemporaryFileSystem=/tmp:rw,size=64M", "--property=WorkingDirectory=/tmp",
           "--property=MemoryMax=2G", "--property=MemorySwapMax=0", "--property=CPUQuota=200%",
           "--property=TasksMax=96", "--property=RuntimeMaxSec=750",
           "--setenv=HOME=/tmp", "--setenv=TMPDIR=/tmp", "--setenv=MPLCONFIGDIR=/tmp/mpl",
           "--setenv=OMP_NUM_THREADS=1", "--setenv=OPENBLAS_NUM_THREADS=1",
           "--setenv=MKL_NUM_THREADS=1", "--setenv=NUMEXPR_NUM_THREADS=1",
           str(RUNTIME), "-I", "-B", str(root / "scripts/qualify_native_solver_memory.py"),
           "worker", str(root), method, manifest_sha, revision]
    process = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=780)
    result = {"schema": "geophysics.native-solver-host/v1", "revision": revision,
              "manifest_sha256": manifest_sha, "method": method, "exit": process.returncode,
              "limits": {"memory_bytes": 2*1024**3, "scratch_bytes": 64*1024**2,
                         "runtime_seconds": 750, "cpu_quota_percent": 200},
              "production_activated": False, "application_admission": False}
    if process.returncode == 0:
        require(len(process.stdout) <= 4096)
        observed = json.loads(process.stdout)
        require(observed["revision"] == revision and observed["method"] == method)
        result["worker"] = observed
    else:
        state = subprocess.run(["/usr/bin/systemctl", "show", unit+".service",
                                "-p", "Result", "-p", "ExecMainStatus", "-p", "MemoryPeak",
                                "-p", "CPUUsageNSec"], capture_output=True, text=True, timeout=10)
        result["unit_state"] = {k: v for line in state.stdout.splitlines() if "=" in line
                                for k, v in [line.split("=", 1)]
                                if k in {"Result", "ExecMainStatus", "MemoryPeak", "CPUUsageNSec"}
                                and re.fullmatch("[A-Za-z0-9-]+", v)}
    raw = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    fd = os.open(receipt, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o400)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"receipt": str(receipt), "sha256": digest(raw)}), flush=True)


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 6)
        mode, root, method, manifest_sha, revision = sys.argv[1:]
        root = Path(root)
        require(method in METHODS)
        if mode == "controller":
            controller(root, method, manifest_sha, revision)
        elif mode == "worker":
            bind(root, manifest_sha, revision)
            worker(root, method, revision)
        else:
            require(False)
    except Exception:
        print("native_solver_qualification_refused", file=sys.stderr)
        raise SystemExit(2) from None
