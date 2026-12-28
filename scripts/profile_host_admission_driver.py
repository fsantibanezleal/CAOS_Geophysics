"""Fixed-account worker for the root-operated profile HA-05 runner.

Invoked only by profile_host_admission.py after source/runtime binding.
No command, input path, method or limit comes from the DynamicUser sandbox.
"""
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import re
import sys
import threading
import time

BASE = Path(sys.argv[1]) if len(sys.argv) == 2 else None
if BASE is None or not BASE.is_absolute() or not sys.flags.isolated or not sys.dont_write_bytecode:
    raise SystemExit(2)
sys.path[:0] = [str(BASE / "source"), str(BASE / "source/tests/api")]
config_raw = Path("/etc/fasl/geophysics-profile-host-admission-v1.json").read_bytes()
config = json.loads(config_raw)
manifest = json.loads((Path("/etc/fasl") / ("geophysics-profile-host-" + BASE.name + ".json")).read_bytes())
if os.geteuid() != config["uid"] or config["data_root"] != "/srv/fasl-data/geophysics-profile-host-" + BASE.name:
    raise SystemExit(2)
data = Path(config["data_root"])
os.environ["GEOPHYSICS_DB_PATH"] = str(data / "api.sqlite3")

import psutil
from fastapi.testclient import TestClient
from app.config import Settings
from app.server import create_app
from app.worker import run_one
from app.bundle import verify_bundle
from app.processing_contract import canonical_bytes
from tests.api.conftest import ApiHarness
from tests.api.test_local_auth import provision, login
from test_profile_jobs import owned_dataset

NOMINAL = 20
MIB = 1024**2
STAGE = "startup"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def p95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def worker_controls():
    status = Path("/proc/self/status").read_text()
    if (not re.search(r"^NoNewPrivs:\s+0$", status, re.M) or
            not re.search(r"^CapEff:\s+0+$", status, re.M) or
            Path("/proc/self/ns/net").stat().st_ino == int(os.environ["GEOPHYSICS_HOST_NETNS_INODE"])):
        raise ValueError("worker_privilege_or_network")
    line = next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
    group = Path("/sys/fs/cgroup") / line[3:].lstrip("/")
    if not group.resolve().is_relative_to(Path("/sys/fs/cgroup")):
        raise ValueError("worker_cgroup")
    controls = {key:(group / key).read_text().strip() for key in ("memory.max","memory.swap.max","cpu.max","pids.max")}
    if controls != {"memory.max":str(2*1024**3),"memory.swap.max":"0","cpu.max":"200000 100000","pids.max":"96"}:
        raise ValueError("worker_limits")
    if not os.statvfs(BASE / "source").f_flag & os.ST_RDONLY or os.statvfs(data).f_flag & os.ST_RDONLY:
        raise ValueError("worker_mounts")
    return controls


def main():
    global STAGE
    STAGE = "controls"
    controls = worker_controls()
    # A new isolated database is required. Never adopt another run's jobs.
    if (data / "api.sqlite3").exists():
        raise ValueError("fresh_database_required")
    STAGE = "migration"
    from alembic import command
    from alembic.config import Config
    migration = Config(str(BASE / "source/app/alembic.ini"))
    migration.set_main_option("script_location", str(BASE / "source/app/migrations"))
    command.upgrade(migration, "head")
    STAGE = "api"
    settings = Settings(data_dir=data, auth_secret=secrets.token_hex(32), public_origin="http://testserver",
                        cookie_secure=False, auth_mode="local", profile_online_enabled=True,
                        profile_linux_host_admission=True, profile_python=Path(config["python"]),
                        profile_linux_supervisor=Path(config["source_root"]) / "scripts/profile_linux_supervisor.py")
    messages = []
    async def capture(*args):
        messages.append(1)
    app = create_app(settings, capture)
    rows, memory, disk, parent = [], [], [], []
    stop = threading.Event()
    def sample():
        process = psutil.Process()
        while not stop.wait(.1):
            memory.append(psutil.virtual_memory().available)
            disk.append(psutil.disk_usage(str(data)).free)
            parent.append(process.memory_info().rss)
    monitor = threading.Thread(target=sample, daemon=True)
    monitor.start()
    try:
        with TestClient(app) as client:
            harness = ApiHarness(client, app, settings, messages)
            provision(harness, username="profile-host-owner@example.org")
            assert login(harness, username="profile-host-owner@example.org").status_code == 204
            for method, filename, sensors, count in (("ert_ohm","slagdump.ohm",38,222),
                                                      ("traveltime_sgt","koenigsee.sgt",63,714)):
                raw = (BASE / "inputs" / filename).read_bytes()
                assert sha(raw) == manifest["inputs"][filename]
                project, asset, dataset, meta = owned_dataset(harness, raw, method, sensors, count)
                base = f"/api/projects/{project['id']}/jobs"
                for _ in range(NOMINAL):
                    STAGE = "job"
                    response = harness.request("POST", base, json=dict(dataset_id=dataset["dataset_id"],
                                               method_id=meta["method"], parameters={}))
                    assert response.status_code == 202
                    job = response.json()["job_id"]
                    start = time.monotonic()
                    assert asyncio.run(run_one(settings)) == job
                    elapsed = time.monotonic() - start
                    state = client.get(base + "/" + job).json()
                    assert state["state"] == "succeeded"
                    result = client.get(state["result_url"]).json()
                    execution = result["linux_execution"]
                    assert result["numerical_verdict"] == "passed" and execution["extinction"] == "proved"
                    assert execution["guardian_status"] == "complete" and execution["failure"] is None
                    assert result["linux_installation"]["configuration_sha256"] == sha(config_raw)
                    assert client.get(asset["download_url"]).content == raw
                    bundle = client.get(base + "/" + job + "/export")
                    assert bundle.status_code == 200 and verify_bundle(bundle.content)[2] == result
                    resources = execution["resources"]
                    rss = resources["sampled_unit_rss_peak_bytes"]
                    retained_bytes = sum(v["bytes"] for v in execution["retained"].values())
                    assert type(rss) is int and rss > 0 and resources["exact_group_removed"]
                    scratch_peak, scratch_samples = resources["sampled_scratch_peak_bytes"], resources["scratch_samples"]
                    assert type(scratch_peak) is int and 0 < scratch_peak <= resources["hard_writable_scratch_bytes"]
                    assert type(scratch_samples) is int and scratch_samples > 0
                    cpu = resources["unit_cpu"]
                    assert cpu["unit"] == execution["unit"] and cpu["final"] is True
                    assert type(cpu["usage_ns"]) is int and cpu["usage_ns"] > 0
                    rows.append(dict(method=meta["method"], job_id=job, wall_seconds=elapsed,
                                     unit_rss_peak_bytes=rss, retained_bytes=retained_bytes,
                                     sampled_scratch_peak_bytes=scratch_peak, scratch_samples=scratch_samples,
                                     unit_cpu_ns=cpu["usage_ns"],
                                     scratch_hard_limit_bytes=resources["hard_writable_scratch_bytes"],
                                     result_sha256=sha(canonical_bytes(result)), bundle_sha256=sha(bundle.content)))
            provision(harness, username="profile-host-other@example.org")
            assert login(harness, username="profile-host-other@example.org").status_code == 204
            assert client.get(base + "/" + job).status_code == 404
            assert not messages
    finally:
        stop.set()
        monitor.join()
    assert memory and disk and parent
    STAGE = "summary"
    summaries = {}
    for method in ("ert.topographic-profile/v1", "traveltime.first-arrival-profile/v1"):
        selected = [row for row in rows if row["method"] == method]
        assert len(selected) == NOMINAL
        wall = p95([r["wall_seconds"] for r in selected])
        rss = p95([r["unit_rss_peak_bytes"] for r in selected])
        retained = p95([r["retained_bytes"] for r in selected])
        scratch = p95([r["sampled_scratch_peak_bytes"] for r in selected])
        cpu = p95([r["unit_cpu_ns"] for r in selected])
        assert wall < .7 * 600 and rss < .7 * 2 * 1024**3 and scratch < .7 * 64 * MIB and retained < .7 * 64 * MIB
        summaries[method] = dict(p95_wall_seconds=wall, p95_unit_rss_bytes=rss,
                                 p95_retained_bytes=retained, p95_sampled_scratch_bytes=scratch,
                                 p95_unit_cpu_ns=cpu)
    # The sum is a conservative bound, not a simultaneous process-tree sample.
    assert min(memory) >= (2048 + 512 + 1024) * MIB and min(disk) >= 64 * MIB
    print(json.dumps(dict(schema="geophysics.profile-host-worker/v1", revision=manifest["revision"],
                          configuration_sha256=sha(config_raw), jobs=rows, summaries=summaries,
                          minimum_host_available_bytes=min(memory), minimum_host_free_bytes=min(disk),
                          parent_rss_peak_bytes=max(parent), worker_controls=controls, owner_isolation=True,
                          host_admission=False, cpu_accounting_admitted=False), sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("profile_host_worker_failed:" + STAGE, file=sys.stderr, flush=True)
        raise SystemExit(2) from None
