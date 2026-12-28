"""Isolated maximum-dimension synthetic scientific controls, one method per run."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

BASE = Path("/opt/fasl-admission/geophysics/control-5029b2fc")
EVIDENCE = Path("/var/lib/geophysics-deploy")
CUSTODY = Path("/srv/fasl-data/geophysics-profile-control-custody-control-5029b2fc")
CONFIG = Path("/etc/fasl/geophysics-profile-host-control-v1.json")
CONFIG_SHA = "51743035ff63a6ff02c8c67676f8cb9009dd38016a9ffe762de63f8d9c502c71"
BINDING_SHA = "cbb6337d13f283afb2e253da0fab8a3ce709e3f895e3ee31a023ca6bcd9eefb0"
METHODS = {"ert_ohm": (512, 4096), "traveltime_sgt": (1024, 4096)}
STAGE = "binding"
STAGES = {"binding","imports","parse","setup","startup","login","admission","execute","recovery","export"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok):
    if not ok:
        raise ValueError("dimension_control_refused")


def worker_diagnostic(stderr):
    """Extract only a fixed stage from systemd-run's mixed diagnostic stream."""
    for line in stderr.splitlines():
        prefix = b"profile_dimension_control_refused:"
        if line.startswith(prefix):
            stage = line[len(prefix):].decode("ascii",errors="ignore")
            if stage in STAGES:
                return stage
    return "worker_failure"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture(method):
    """Deterministic synthetic stress geometry. No provider observations."""
    if method == "ert_ohm":
        sensors = [f"{i/10:g} 0" for i in range(512)]
        candidates = [(a, d) for d in range(1, 171) for a in range(1, 513-3*d)]
        # Spread the selected quadrupoles across spans and profile positions.
        selected = [candidates[i * len(candidates) // 2048] for i in range(2048)]
        rows = []
        for a, d in selected:
            b, m, n = a+3*d, a+d, a+2*d
            resistance = f"{1/d:.8g}"
            rows.extend((f"{a} {b} {m} {n} {resistance}", f"{m} {n} {a} {b} {resistance}"))
        lines = ["# Synthetic Wenner homogeneous half-space control", "512# Number of sensors", "#x z",
                 *sensors, "4096# Number of data", "#a b m n R", *rows]
    elif method == "traveltime_sgt":
        sensors = [f"{i/10:g} 0" for i in range(1024)]
        pairs = [(s, (s-1+d) % 1024+1) for s in range(1, 1025) for d in (1, 2, 4, 8)]
        # Homogeneous 1000 m/s first arrivals on the synthetic flat line.
        lines = ["1024 # shot/geophone points", "#x y", *sensors, "4096 # measurements",
                 "#s g t", *(f"{s} {g} {abs(s-g)*0.0001:.4f}" for s, g in pairs)]
    else:
        raise ValueError("dimension_method")
    raw = ("\n".join(lines)+"\n").encode()
    require(0 < len(raw) <= 1_000_000)
    return raw


def worker(overlay, method):
    global STAGE
    require(os.geteuid() != 0 and sha(Path(__file__).read_bytes()) == overlay)
    sys.path[:0] = [str(BASE/"source"), str(BASE/"source/tests/api"), str(BASE/"source/data-pipeline")]
    driver = load("control_driver", BASE/"source/scripts/profile_host_controls_driver.py")
    driver.BASE, driver.EXPECTED = BASE, CONFIG_SHA
    config = driver.bind()
    os.environ["GEOPHYSICS_DB_PATH"] = str(Path(config["data_root"])/"api.sqlite3")
    STAGE = "imports"
    from fastapi.testclient import TestClient
    from app.server import create_app
    from app.bundle import verify_bundle
    from app.processing_contract import canonical_bytes
    from tests.api.conftest import ApiHarness
    from tests.api.test_local_auth import login
    from test_profile_jobs import owned_dataset
    import ert
    import traveltime
    STAGE = "parse"
    raw = fixture(method)
    sensors, count = METHODS[method]
    if method == "ert_ohm":
        parsed = ert.parse_ohm_bytes(raw)
        require(len(parsed.sensors_xz_m) == sensors and len(parsed.abmn) == count)
    else:
        parsed = traveltime.parse_sgt_bytes(raw)
        require(len(parsed.sensor_xy_m) == sensors and len(parsed.time_s) == count)
        require(len(traveltime.shot_splits(parsed, policy="supplied-whole-shot/v1")) == 2)
    async def capture(*_):
        raise ValueError("unexpected_message")
    STAGE = "setup"
    settings = driver.settings_for(config)
    app = create_app(settings, capture)
    STAGE = "startup"
    with TestClient(app) as client:
        harness = ApiHarness(client, app, settings, [])
        STAGE = "login"
        require(login(harness, username="profile-control-owner@example.org").status_code == 204)
        STAGE = "admission"
        project, asset, dataset, meta = owned_dataset(harness, raw, method, sensors, count)
        path = "/api/projects/"+project["id"]+"/jobs"
        response = harness.request("POST", path, json=dict(dataset_id=dataset["dataset_id"],
                                                          method_id=meta["method"], parameters={}))
        require(response.status_code == 202)
        job = response.json()["job_id"]
        require(str(uuid.UUID(job)) == job)
        STAGE = "execute"
        child = subprocess.Popen([sys.executable,"-I","-B",str(BASE/"source/scripts/profile_host_controls_driver.py"),
                                  "worker",str(BASE),CONFIG_SHA],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        require(driver.finish(child) == job)
        state = client.get(path+"/"+job).json()
        if state["state"] == "failed":
            STAGE = "recovery"
            import asyncio
            from app.worker import _worker_lock
            from app.profile_linux_recovery import recover_job
            with _worker_lock(settings.data_dir):
                manifest = asyncio.run(recover_job(settings,job))
            print(json.dumps(dict(method=method, job_id=job, sensors=sensors, measurements=count,
                                  input_bytes=len(raw), input_sha256=sha(raw), state="failed",
                                  archived=True, archive_sha256=sha(canonical_bytes(manifest))),
                             sort_keys=True),flush=True)
            return
        require(state["state"] == "succeeded")
        STAGE = "export"
        result = client.get(state["result_url"]).json()
        bundle = client.get(path+"/"+job+"/export")
        require(bundle.status_code == 200 and verify_bundle(bundle.content)[2] == result and
                client.get(asset["download_url"]).content == raw)
        print(json.dumps(dict(method=method, job_id=job, sensors=sensors, measurements=count, state="succeeded",
                              input_bytes=len(raw), input_sha256=sha(raw),
                              numerical_verdict=result["numerical_verdict"],
                              result_sha256=sha(canonical_bytes(result))),sort_keys=True),flush=True)


def root(overlay, method):
    require(os.geteuid() == 0 and sys.flags.isolated and sys.dont_write_bytecode and
            sha(Path(__file__).read_bytes()) == overlay and method in METHODS)
    old = BASE.parent/"ha05-b0f6cf91-r3"
    manifest = Path("/etc/fasl/geophysics-profile-host-ha05-b0f6cf91-r3.json").read_bytes()
    require(sha(manifest) == "bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0")
    runner = old/"source/scripts/profile_host_admission.py"
    require(sha(runner.read_bytes()) == json.loads(manifest)["files"]["scripts/profile_host_admission.py"])
    mod = load("bound_runner", runner)
    _, _, _, _, python = mod.bind(old.name)
    binding = mod.sealed(EVIDENCE/"control-5029b2fc-binding.json",2*1024**2)
    require(sha(binding) == BINDING_SHA)
    mod.verify_source(BASE/"source", json.loads(binding)["files"])
    require(sha(mod.sealed(CONFIG,65536)) == CONFIG_SHA)
    import pwd
    account = pwd.getpwnam("geophysics-control-v1")
    cmd = mod.worker_command(BASE,BASE.name,json.loads(CONFIG.read_bytes()),account,python,
                             Path("/proc/1/ns/net").stat().st_ino)
    cmd[1] = "--unit=geophysics-profile-dimension-"+uuid.uuid4().hex
    cmd = ["--property=RuntimeMaxSec=750" if x == "--property=RuntimeMaxSec=40000" else x for x in cmd]
    cmd[-2:] = [str(Path(__file__).resolve()),"worker",overlay,method]
    process = subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=780)
    require(len(process.stdout) < 65536 and len(process.stderr) < 65536)
    row = None
    diagnostic = None
    if process.returncode == 0:
        row = json.loads(process.stdout)
        job = row["job_id"]
        require(str(uuid.UUID(job)) == job)
        raw = mod.sealed(CUSTODY/(job+".receipt.json"),65536)
        receipt = json.loads(raw)
        require(receipt["job_id"] == job and receipt["configuration_sha256"] == CONFIG_SHA and
                receipt["extinction"] == "proved" and receipt["guardian_status"] == "complete")
        row.update(receipt_sha256=sha(raw), resources=receipt["resources"])
    else:
        diagnostic = worker_diagnostic(process.stderr)
    raw = json.dumps(dict(schema="geophysics.profile-dimension-control/v1",overlay_sha256=overlay,
                          binding_sha256=BINDING_SHA,method=method,worker_exit=process.returncode,
                          row=row,diagnostic=diagnostic,host_admission=False,production_activated=False),
                     sort_keys=True,separators=(",",":")).encode()
    path = EVIDENCE/("control-5029b2fc-dimension-"+method+"-"+overlay[:12]+".json")
    fd = os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o400)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps(dict(receipt=str(path),sha256=sha(raw))),flush=True)


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 4 and sys.argv[1] in ("root","worker") and
                re.fullmatch("[0-9a-f]{64}",sys.argv[2]) and sys.argv[3] in METHODS)
        (root if sys.argv[1] == "root" else worker)(sys.argv[2],sys.argv[3])
    except Exception:
        print("profile_dimension_control_refused:"+STAGE,file=sys.stderr,flush=True)
        raise SystemExit(2) from None
