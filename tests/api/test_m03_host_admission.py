"""Explicit Linux VPS admission for the authenticated M03 child worker."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import platform
import sys
import threading
import time

import psutil
import pytest

from app.magnetic_contract import METHOD_ID
from app.processing_contract import canonical_bytes
from app.worker import run_one
from tests.api.test_host_admission import assert_reserved_host_headroom, rank95
from tests.api.test_magnetic_upload import magnetic_original, metadata, options


ROOT = Path(__file__).resolve().parents[2]
HOST = os.environ.get("GEOPHYSICS_RUN_M03_HOST_ADMISSION") == "1"
MIB = 1024 ** 2
API_MEMORY_RESERVATION_BYTES = 512 * MIB
BOOTSTRAP_CONTROLLER_MEMORY_RESERVATION_BYTES = 1024 * MIB
NOMINAL_RUNS = 20


def _receipt(path: Path, value: dict) -> None:
    with path.open("xb") as stream:
        stream.write(canonical_bytes(value))


def _state_receipt(name: str, value: dict) -> None:
    state_directory = Path(os.environ["STATE_DIRECTORY"])
    assert state_directory.is_dir(), "Transient private systemd StateDirectory must persist during the run"
    _receipt(state_directory / name, value)


def _check_restricted_linux_identity() -> None:
    assert sys.platform == "linux" and os.geteuid() != 0, "Restricted Linux identity required"
    assert os.environ.get("STATE_DIRECTORY"), "Transient private systemd StateDirectory required"
    assert "include-system-site-packages = false" in (Path(sys.prefix) / "pyvenv.cfg").read_text()


def _effective_systemd_controls() -> dict:
    cgroup = next(line.split("::", 1)[1].strip("/") for line in Path("/proc/self/cgroup").read_text().splitlines()
                  if line.startswith("0::"))
    root = Path("/sys/fs/cgroup").resolve(strict=True)
    directory = (root / cgroup).resolve(strict=True)
    assert directory == root or root in directory.parents, "Process cgroup must remain under the host cgroup mount"
    controls = {name: (directory / name).read_text().strip() for name in (
        "memory.max", "memory.high", "memory.swap.max", "memory.peak", "cpu.max", "pids.max")}
    assert controls["memory.max"] == str(2 * 1024 ** 3)
    assert controls["memory.high"] == str(1536 * MIB)
    assert controls["memory.swap.max"] == "0"
    assert controls["cpu.max"] == "200000 100000"
    assert controls["pids.max"] == "96"
    self_netns = Path("/proc/self/ns/net").stat().st_ino
    host_netns = int(os.environ["GEOPHYSICS_HOST_NETNS_INODE"])
    assert self_netns != host_netns, "Admission worker must use a private network namespace"
    controls["private_network_namespace_inode"] = self_netns
    controls["host_network_namespace_inode"] = host_netns
    return controls


@pytest.mark.skipif(not HOST, reason="explicit isolated ML VPS M03 gate only")
def test_m03_twenty_authenticated_jobs_fit_the_actual_host(make_harness, tmp_path: Path) -> None:
    _check_restricted_linux_identity()
    systemd_controls = _effective_systemd_controls()
    harness = make_harness(magnetic_online_enabled=True)
    harness.account(email="m03-admission@example.org")
    project = harness.project("M03 isolated host admission")
    raw = magnetic_original()
    source_hash = hashlib.sha256(raw).hexdigest()
    uploaded = harness.upload(project["id"], raw, metadata(raw))
    assert uploaded.status_code == 201, uploaded.text
    declared = harness.request("POST", f"/api/projects/{project['id']}/datasets",
                               json={"asset_id": uploaded.json()["asset_id"],
                                     "magnetic_request": options()})
    assert declared.status_code == 201, declared.text
    dataset = declared.json()

    rows: list[dict] = []
    read_latencies_ms: list[float] = []
    available_bytes: list[int] = []
    free_bytes: list[int] = []
    parent_tree_rss_bytes: list[int] = []
    halted = threading.Event()

    def monitor() -> None:
        while not halted.wait(.05):
            available_bytes.append(psutil.virtual_memory().available)
            free_bytes.append(psutil.disk_usage(tmp_path).free)
            parent = psutil.Process()
            total = parent.memory_info().rss
            for child in parent.children(recursive=True):
                try:
                    total += child.memory_info().rss
                except psutil.NoSuchProcess:
                    pass
            parent_tree_rss_bytes.append(total)

    sampler = threading.Thread(target=monitor, daemon=True)
    sampler.start()
    try:
        for ordinal in range(NOMINAL_RUNS):
            queued = harness.request("POST", f"/api/projects/{project['id']}/jobs", json={
                "dataset_id": dataset["dataset_id"], "method_id": METHOD_ID,
                "parameters": {"grid_spacing_m": 20, "holdout_fraction": .2,
                               "seed": f"m03-host-admission-{ordinal:02d}"},
            })
            assert queued.status_code == 202, queued.text
            job_id = queued.json()["job_id"]
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(lambda: asyncio.run(run_one(harness.settings)))
                while not future.done():
                    started = time.perf_counter()
                    response = harness.client.get(f"/api/projects/{project['id']}/jobs/{job_id}")
                    read_latencies_ms.append((time.perf_counter() - started) * 1000)
                    assert response.status_code == 200, response.text
                    time.sleep(.05)
                assert future.result() == job_id
            terminal = harness.client.get(f"/api/projects/{project['id']}/jobs/{job_id}")
            assert terminal.status_code == 200, terminal.text
            status = terminal.json()
            assert status["state"] == "succeeded", status.get("error")
            result = harness.client.get(f"/api/projects/{project['id']}/jobs/{job_id}/result")
            assert result.status_code == 200, result.text
            assert result.json()["raw_sha256"] == source_hash
            assert result.json()["claims"]["source_hash_recomputed_from_original_bytes"] is True
            assert result.json()["heldout_interpolation"]["supported_heldout_row_count"] > 0
            export = harness.client.get(f"/api/projects/{project['id']}/jobs/{job_id}/export")
            assert export.status_code == 200, export.text
            rows.append({key: status[key] for key in (
                "job_id", "method_id", "dataset_sha256", "request_sha256", "preflight",
                "wall_ms", "peak_rss_bytes", "scratch_bytes", "result_sha256")})
        assert len(rows) == NOMINAL_RUNS
    except BaseException as error:
        halted.set()
        sampler.join(timeout=2)
        _state_receipt("m03-host-admission-incomplete.json", {
            "schema": "geophysics.m03-host-admission-incomplete/v1",
            "failure_type": type(error).__name__, "failure": str(error), "rows": rows,
            "source_sha256": source_hash, "source_bytes": len(raw), "admission_passed": False,
            "available_memory_samples": available_bytes, "free_disk_samples": free_bytes,
            "read_samples_ms": read_latencies_ms,
        })
        raise
    finally:
        halted.set()
        sampler.join(timeout=2)

    summary = {
        "sample_count": len(rows),
        "p95_wall_ms": rank95([row["wall_ms"] for row in rows]),
        "p95_rss_bytes": rank95([row["peak_rss_bytes"] for row in rows]),
        "p95_scratch_bytes": rank95([row["scratch_bytes"] for row in rows]),
        "limits": rows[0]["preflight"],
    }
    limits = summary["limits"]
    assert summary["p95_wall_ms"] < .7 * limits["wall_limit_seconds"] * 1000
    assert summary["p95_rss_bytes"] < .7 * limits["memory_limit_bytes"]
    assert summary["p95_scratch_bytes"] < .7 * limits["scratch_limit_bytes"]
    assert read_latencies_ms and rank95(read_latencies_ms) < 1000
    assert_reserved_host_headroom(
        minimum_available_memory_bytes=min(available_bytes),
        minimum_free_disk_bytes=min(free_bytes),
        worker_memory_bytes=limits["memory_limit_bytes"],
        api_memory_bytes=API_MEMORY_RESERVATION_BYTES,
        controller_memory_bytes=BOOTSTRAP_CONTROLLER_MEMORY_RESERVATION_BYTES,
        job_scratch_bytes=limits["scratch_limit_bytes"],
    )
    receipt = {
        "schema": "geophysics.m03-host-admission/v1", "status": "measured-authored-control-only",
        "system": platform.platform(), "python": platform.python_version(), "effective_uid": os.geteuid(),
        "state_directory": os.environ["STATE_DIRECTORY"], "public_listener": False,
        "effective_systemd_controls": systemd_controls,
        "online_feature_flag_only_in_isolated_test_settings": True,
        "source_sha256": source_hash, "source_bytes": len(raw), "dataset_id": dataset["dataset_id"],
        "code_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in (
            "app/worker.py", "app/magnetic_compute.py", "app/magnetic_contract.py",
            "app/magnetic_bundle.py", "data-pipeline/magnetic_processing.py",
            "tests/api/test_m03_host_admission.py")},
        "methods": {METHOD_ID: summary}, "jobs": rows,
        "sampler_interval_seconds": .05,
        "observed_parent_plus_child_peak_rss_bytes": max(parent_tree_rss_bytes),
        "minimum_available_host_memory_bytes": min(available_bytes),
        "minimum_free_disk_bytes": min(free_bytes),
        "application_read_samples": len(read_latencies_ms),
        "application_read_p95_ms": rank95(read_latencies_ms),
        "application_read_max_ms": max(read_latencies_ms),
        "read_scope": "Authenticated TestClient during actual M03 child jobs; not public nginx/TLS latency",
        "capacity_reservations": {
            "worker_memory_bytes": limits["memory_limit_bytes"],
            "api_memory_bytes": API_MEMORY_RESERVATION_BYTES,
            "bootstrap_controller_memory_bytes": BOOTSTRAP_CONTROLLER_MEMORY_RESERVATION_BYTES,
            "one_job_scratch_bytes": limits["scratch_limit_bytes"],
            "candidate_and_rollback_inventory_included": False,
            "existing_projects_included": False,
        },
        "scientific_boundary": "Authored planar control only; no Charleston, provider field or geological accuracy claim.",
        "admission_passed": True,
    }
    _state_receipt("m03-host-admission.json", receipt)
