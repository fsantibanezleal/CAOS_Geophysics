"""Fail-closed checks for the explicitly gated ML VPS admission path."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from scripts.verify_single_vps_release import VerificationError, validate_capacity


ROOT = Path(__file__).resolve().parents[2]


def _capacity(*, free_disk: int, available_memory: int) -> dict:
    return {
        "schema": "geophysics.release-capacity/v1",
        "observed_at": "2026-12-12T20:00:00Z",
        "free_disk_bytes": free_disk,
        "additional_release_bytes": 700,
        "job_scratch_bytes": 300,
        "available_memory_bytes": available_memory,
        "worker_memory_bytes": 400,
        "api_memory_bytes": 200,
        "controller_memory_bytes": 100,
        "releases": [
            {"id": "current", "role": "current", "bytes": 900},
            {"id": "rollback-a", "role": "rollback", "bytes": 800},
            {"id": "rollback-b", "role": "rollback", "bytes": 700},
        ],
    }


def test_adversarial_candidate_inventory_rejects_underfunded_capacity_and_stale_data():
    now = datetime(2026, 12, 12, 20, 2, tzinfo=timezone.utc)
    enough = _capacity(free_disk=1000, available_memory=700)
    result = validate_capacity(enough, now=now)
    assert result == {
        "supplied_inventory_consistent": True,
        "host_measurement_verified": False,
        "retained_releases": 3,
    }

    for value in (
        _capacity(free_disk=999, available_memory=700),
        _capacity(free_disk=1000, available_memory=699),
    ):
        with pytest.raises(VerificationError, match="capacity_insufficient"):
            validate_capacity(value, now=now)

    stale = _capacity(free_disk=1000, available_memory=700)
    stale["observed_at"] = "2026-12-12T19:56:59Z"
    with pytest.raises(VerificationError, match="capacity_stale"):
        validate_capacity(stale, now=now)


def test_adversarial_release_inventory_requires_one_current_and_two_distinct_rollbacks():
    now = datetime(2026, 12, 12, 20, 2, tzinfo=timezone.utc)
    value = _capacity(free_disk=1000, available_memory=700)
    value["releases"][2]["id"] = value["releases"][1]["id"]
    with pytest.raises(VerificationError, match="retention_contract"):
        validate_capacity(value, now=now)

    value = _capacity(free_disk=1000, available_memory=700)
    value["releases"] = value["releases"][:2]
    with pytest.raises(VerificationError, match="retention_contract"):
        validate_capacity(value, now=now)


def test_adversarial_host_runner_requires_immutable_run_and_restricted_systemd_execution():
    for relative, expected_python in (
        ("scripts/server_mt_admission.sh", '"$REPO/.venv/bin/python"'),
        ("scripts/server_gravity_l2_admission.sh", '"$API_PYTHON"'),
        ("scripts/server_m03_admission.sh", '"$REPO/.venv/bin/python"'),
    ):
        script = (ROOT / relative).read_text(encoding="utf-8")
        for required in (
            "set -Eeuo pipefail",
            "[[ $# != 1 || ! \"$1\" =~ ^[a-z0-9]",
            '"$(id -u)" != 0',
            "admission-source-revision.txt",
            "systemd-run --unit=",
            "--property=DynamicUser=yes",
            "--property=PrivateNetwork=yes",
            "--property=ProtectSystem=strict",
            "--property=NoNewPrivileges=yes",
            "--property=MemoryMax=2G",
            expected_python,
        ):
            assert required in script, f"{relative} missing {required!r}"
        assert "--property=PrivateNetwork=no" not in script
        assert "pytest" in script


def test_adversarial_host_benchmark_is_explicit_linux_admission_not_a_local_substitute():
    source = (ROOT / "tests/api/test_online_mt_benchmark.py").read_text(encoding="utf-8")
    host_test = (ROOT / "tests/api/test_host_admission.py").read_text(encoding="utf-8")
    m03_host_test = (ROOT / "tests/api/test_m03_host_admission.py").read_text(encoding="utf-8")
    assert 'GEOPHYSICS_RUN_LOCAL_MT_BENCHMARK' in source
    assert 'pytest.mark.skipif(os.environ.get("GEOPHYSICS_RUN_LOCAL_MT_BENCHMARK") != "1"' in source
    assert 'sys.platform == "linux" and os.geteuid() != 0' in host_test
    assert 'GEOPHYSICS_RUN_M03_HOST_ADMISSION' in m03_host_test
    assert 'NOMINAL_RUNS = 20' in m03_host_test
    assert 'controls["memory.max"]' in m03_host_test and 'controls["memory.swap.max"] == "0"' in m03_host_test
    assert 'controls["cpu.max"] == "200000 100000"' in m03_host_test
    assert 'self_netns != host_netns' in m03_host_test
    assert 'GEOPHYSICS_HOST_NETNS_INODE' in (ROOT / "scripts/server_m03_admission.sh").read_text(encoding="utf-8")
    assert 'state_directory / name' in m03_host_test
    assert '--property="StateDirectory=$STATE"' in (ROOT / "scripts/server_m03_admission.sh").read_text(encoding="utf-8")
    assert "nominal" in source and "upper" in source and "malformed" in source


def test_adversarial_parent_crash_gate_preserves_disputed_stage_and_refuses_automatic_recovery():
    source = (ROOT / "tests/api/test_host_admission.py").read_text(encoding="utf-8")
    crash = source.split("def test_real_parent_crash_and_recovery", 1)[1].split("\ndef ", 1)[0]
    for required in (
        "signal.SIGKILL",
        "Scientific child survived real parent loss",
        "private_recovery_required",
        'state["state"] == "failed"',
        "stage.is_dir()",
        "preserved_staging_hashes",
        "retry_result_sha256",
    ):
        assert required in crash


def test_adversarial_host_guide_excludes_release_claims_and_off_host_backup_gate():
    guide = (ROOT / "docs/guides/12_actual_host_admission.md").read_text(encoding="utf-8")
    for required in (
        "does not establish recovery of field geology",
        "two rollback releases",
        "public HTTPS",
        "scientific",
        "No SMTP or off-host backup prerequisite applies",
    ):
        assert required.lower() in guide.lower()
