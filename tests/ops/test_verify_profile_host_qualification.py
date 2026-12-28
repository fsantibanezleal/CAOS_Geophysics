"""Synthetic contract tests for the read-only host evidence verifier."""
import copy
import importlib.util
import json
from pathlib import Path
from uuid import UUID

import pytest

spec = importlib.util.spec_from_file_location(
    "host_evidence", Path(__file__).resolve().parents[2] / "scripts/verify_profile_host_qualification.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def fixture(mutation=None, sampled=False, cpu=False):
    h = lambda n: f"{n:064x}"
    revision, config_sha = "a"*40, h(1)
    config = dict(source_hashes={"source.py":h(2)}, environment_sha256=h(3), python_sha256=h(4))
    manifest = dict(inputs={name:h(10+i) for i,name in enumerate(v.METHODS.values())})
    records, jobs = {}, []
    for method, name in v.METHODS.items():
        for _ in range(20):
            job = str(UUID(int=len(jobs)+1))
            rel = dict(job_id=job, method_id=method, raw_sha256=manifest["inputs"][name],
                       dataset_sha256=h(5), request_sha256=h(6))
            install = dict(configuration_sha256=config_sha, environment_sha256=h(3),
                           python_sha256=h(4), invocation_sha256=h(7), source_hashes=config["source_hashes"])
            intent = dict(schema="geophysics.profile-custody-intent/v1", job_id=job,
                          relation=rel, installation=install)
            custody = dict(schema="geophysics.profile-custody/v1", job_id=job, authority_sha256=v.sha(raw(intent)),
                           members={"original":{"sha256":rel["raw_sha256"]},
                                    "dataset.json":{"sha256":h(5)}, "launch.json":{"sha256":h(8)}})
            execution = dict(schema="geophysics.profile-linux-execution/v1", job_id=job, **install,
                request_sha256=h(6), dataset_sha256=h(5), raw_sha256=rel["raw_sha256"],
                unit="geophysics-profile-"+job+".service", launch_attempted=True, failure=None, stop_reason=None,
                extinction="proved", guardian_status="complete", originals_reverified=True,
                held_inputs_state="declared_copies_removed", host_admission=False, cpu_accounting_admitted=False,
                terminal=dict(ExecMainStatus="0", Result="success", MainPID="0", ControlGroup=""),
                resources=dict(exact_group_removed=True, hard_writable_scratch_bytes=64*1024**2,
                    sampled_unit_rss_peak_bytes=100, kernel_memcg_peak_bytes=100, unit_rss_samples=1,
                    memcg_reads=1, memory_events="oom 0\noom_kill 0\noom_group_kill 0"),
                retained={"result.json":{"sha256":h(9),"bytes":90},"stderr.txt":{"sha256":h(10),"bytes":0}},
                wall_seconds=10)
            if sampled:
                execution["resources"].update(sampled_scratch_peak_bytes=4096, scratch_samples=2)
            if cpu:
                execution["resources"]["unit_cpu"] = dict(schema="geophysics.profile-unit-cpu/v1",
                    unit=execution["unit"], source="systemd-CPUUsageNSec", scope="unit_and_descendants",
                    usage_ns=123456, final=True)
            if mutation:
                if mutation == "custody":
                    custody["members"]["original"]["sha256"] = h(99)
                elif mutation == "configuration":
                    intent["installation"]["environment_sha256"] = h(99)
                    execution["environment_sha256"] = h(99)
                    custody["authority_sha256"] = v.sha(raw(intent))
                elif mutation == "oom":
                    execution["resources"]["memory_events"] = "oom 1\noom_kill 0\noom_group_kill 0"
                elif mutation == "extinction":
                    execution["extinction"] = "unproved"
                elif mutation == "raw":
                    execution["raw_sha256"] = h(99)
            records[job] = v.record(job, raw(intent), raw(custody), raw(execution), manifest, config, config_sha)
            jobs.append(dict(job_id=job, method=method, wall_seconds=11, unit_rss_peak_bytes=100,
                retained_bytes=90, scratch_hard_limit_bytes=64*1024**2, result_sha256=h(9), bundle_sha256=h(11)))
            if sampled:
                jobs[-1].update(sampled_scratch_peak_bytes=4096, scratch_samples=2)
            if cpu:
                jobs[-1]["unit_cpu_ns"] = 123456
    summaries = {m:dict(p95_wall_seconds=11, p95_unit_rss_bytes=100, p95_retained_bytes=90) for m in v.METHODS}
    if sampled:
        for summary in summaries.values():
            summary["p95_sampled_scratch_bytes"] = 4096
    if cpu:
        for summary in summaries.values():
            summary["p95_unit_cpu_ns"] = 123456
    worker = dict(schema="geophysics.profile-host-worker/v1", revision=revision, configuration_sha256=config_sha,
        worker_controls=v.CONTROLS, owner_isolation=True, host_admission=False, cpu_accounting_admitted=False,
        jobs=jobs, summaries=summaries, minimum_host_available_bytes=4096*1024**2,
        minimum_host_free_bytes=64*1024**2, parent_rss_peak_bytes=1024)
    q = dict(sandbox_controls=v.CONTROLS, controller=dict(mode="qualified-runs", revision=revision,
             configuration_sha256=config_sha, host_admission=False, worker=worker))
    return q, records, revision, config_sha


def test_complete_recomputes_all_methods():
    q, records, revision, config_sha = fixture()
    body = raw(q)
    assert set(v.complete(body, v.sha(body), revision, config_sha, records)) == set(v.METHODS)
    with pytest.raises(ValueError, match="qualification_digest"):
        v.complete(body, "0"*64, revision, config_sha, records)


def test_complete_requires_matching_scratch_samples():
    q, records, revision, config_sha = fixture(sampled=True)
    body = raw(q)
    assert v.complete(body, v.sha(body), revision, config_sha, records)[list(v.METHODS)[0]]["p95_sampled_scratch_bytes"] == 4096
    q["controller"]["worker"]["jobs"][0]["scratch_samples"] = 1
    body = raw(q)
    with pytest.raises(ValueError, match="job_scratch"):
        v.complete(body, v.sha(body), revision, config_sha, records)


def test_complete_requires_consistent_bound_cpu_measurements():
    q, records, revision, config_sha = fixture(sampled=True, cpu=True)
    body = raw(q)
    assert v.complete(body, v.sha(body), revision, config_sha, records)[list(v.METHODS)[0]]["p95_unit_cpu_ns"] == 123456
    job = q["controller"]["worker"]["jobs"][0]
    job["unit_cpu_ns"] = 1
    body = raw(q)
    with pytest.raises(ValueError, match="job_cpu"):
        v.complete(body, v.sha(body), revision, config_sha, records)
    job.pop("unit_cpu_ns")
    records[job["job_id"]]["cpu"] = None
    body = raw(q)
    with pytest.raises(ValueError, match="mixed_cpu_evidence"):
        v.complete(body, v.sha(body), revision, config_sha, records)


def test_complete_refuses_mixed_scratch_evidence():
    q, records, revision, config_sha = fixture(sampled=True)
    job = q["controller"]["worker"]["jobs"][0]
    records[job["job_id"]]["scratch"] = None
    job.pop("sampled_scratch_peak_bytes")
    job.pop("scratch_samples")
    body = raw(q)
    with pytest.raises(ValueError, match="mixed_scratch_evidence"):
        v.complete(body, v.sha(body), revision, config_sha, records)


def test_complete_rejects_scratch_p95_at_or_above_budget():
    q, records, revision, config_sha = fixture(sampled=True)
    for job in q["controller"]["worker"]["jobs"][:2]:
        job["sampled_scratch_peak_bytes"] = 50*1024**2
        records[job["job_id"]]["scratch"] = 50*1024**2
    body = raw(q)
    with pytest.raises(ValueError, match="scratch_p95_limit"):
        v.complete(body, v.sha(body), revision, config_sha, records)


@pytest.mark.parametrize("mutation", ["duplicate", "wall", "controls", "headroom", "method", "missing"])
def test_reject_inconsistent_benchmark(mutation):
    q, records, revision, config_sha = fixture()
    w = q["controller"]["worker"]
    if mutation == "duplicate":
        w["jobs"][1]["job_id"] = w["jobs"][0]["job_id"]
    elif mutation == "wall":
        w["jobs"][0]["wall_seconds"] = 500
        w["jobs"][1]["wall_seconds"] = 500
    elif mutation == "controls":
        w["worker_controls"] = {}
    elif mutation == "headroom":
        w["minimum_host_available_bytes"] = 1
    elif mutation == "method":
        w["jobs"][0]["method"] = list(v.METHODS)[1]
    else:
        records.pop(next(iter(records)))
    body = raw(q)
    with pytest.raises(ValueError):
        v.complete(body, v.sha(body), revision, config_sha, records)


def test_reject_ambiguous_json_and_nonfinite_measurements():
    with pytest.raises(ValueError, match="duplicate_json_key"):
        v.decode(b'{"a":1,"a":2}')
    with pytest.raises(ValueError, match="nonfinite_json"):
        v.decode(b'{"a":NaN}')
    with pytest.raises(ValueError, match="measurement"):
        v.p95([True])


@pytest.mark.parametrize("mutation", ["custody", "configuration", "oom", "extinction", "raw"])
def test_refuse_invalid_execution_custody(mutation):
    with pytest.raises(ValueError):
        fixture(mutation)
