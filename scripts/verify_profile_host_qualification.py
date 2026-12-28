"""Read-only verification of protected profile host evidence. Never launches work."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
from uuid import UUID

METHODS = {"ert.topographic-profile/v1":"slagdump.ohm",
           "traveltime.first-arrival-profile/v1":"koenigsee.sgt"}
CONTROLS = {"cpu.max":"200000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"96"}
BINDING_KEYS = ("configuration_sha256","environment_sha256","python_sha256","invocation_sha256","source_hashes")


def require(ok, code):
    if not ok:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def hash_value(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}",value), "digest")
    return value


def identifier(value):
    require(type(value) is str and str(UUID(value)) == value, "job_id")
    return value


def decode(raw):
    def pairs(items):
        result = {}
        for key,value in items:
            require(key not in result,"duplicate_json_key")
            result[key] = value
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:require(False,"nonfinite_json"))


def number(value):
    require(type(value) in (int,float) and math.isfinite(value) and value > 0, "measurement")
    return value


def p95(values):
    require(bool(values),"empty_sample")
    return sorted(number(v) for v in values)[math.ceil(.95*len(values))-1]


def sealed(path, limit):
    require(path.is_absolute(),"absolute_evidence_path")
    for p in (path,*path.parents):
        s = p.lstat()
        require(s.st_uid == 0 and not s.st_mode & 0o022 and not stat.S_ISLNK(s.st_mode),"unsealed_evidence")
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        a = os.fstat(fd)
        require(stat.S_ISREG(a.st_mode) and 0 <= a.st_size <= limit,"evidence_size")
        with os.fdopen(os.dup(fd),"rb") as stream:
            raw = stream.read(limit+1)
        b = os.fstat(fd)
        require(len(raw)==a.st_size and (a.st_dev,a.st_ino,a.st_mtime_ns,a.st_ctime_ns)==
                (b.st_dev,b.st_ino,b.st_mtime_ns,b.st_ctime_ns),"evidence_changed")
        return raw
    finally:
        os.close(fd)


def bound_inputs(manifest_raw, manifest_sha, config_raw, config_sha, binding_raw, binding_sha, revision):
    require(sha(manifest_raw)==hash_value(manifest_sha) and sha(config_raw)==hash_value(config_sha) and
            sha(binding_raw)==hash_value(binding_sha),"evidence_digest")
    m,c,b = decode(manifest_raw),decode(config_raw),decode(binding_raw)
    require(re.fullmatch("[0-9a-f]{40}",revision) and m["revision"]==revision and
            m["schema"]=="geophysics.profile-host-binding/v1" and
            c["schema"]=="geophysics.profile-linux-config/v3","binding_revision")
    require(b["controller"]["mode"]=="binding-only" and b["controller"]["revision"]==revision and
            b["controller"]["configuration_sha256"]==config_sha and
            b["controller"]["host_admission"] is False and b["sandbox_controls"]==CONTROLS,
            "sandbox_binding")
    require(m["configuration_sha256"]==config_sha and set(m["inputs"])==set(METHODS.values()),
            "manifest_configuration")
    for path,digest in c["source_hashes"].items():
        require(m["files"].get(path)==hash_value(digest),"source_binding")
    for digest in m["inputs"].values():
        hash_value(digest)
    return m,c


def record(job, intent_raw, custody_raw, execution_raw, manifest, config, config_sha):
    job = identifier(job)
    i,c,e = decode(intent_raw),decode(custody_raw),decode(execution_raw)
    require(i["schema"]=="geophysics.profile-custody-intent/v1" and
            c["schema"]=="geophysics.profile-custody/v1" and
            e["schema"]=="geophysics.profile-linux-execution/v1" and
            i["job_id"]==c["job_id"]==e["job_id"]==job and c["authority_sha256"]==sha(intent_raw),
            "custody_identity")
    rel,install = i["relation"],i["installation"]
    require(rel["job_id"]==job and rel["method_id"] in METHODS and
            rel["raw_sha256"]==manifest["inputs"][METHODS[rel["method_id"]]],"method_binding")
    require(install["configuration_sha256"]==config_sha and install["source_hashes"]==config["source_hashes"]
            and all(install[k]==config[k] for k in ("environment_sha256","python_sha256"))
            and all(e.get(k)==install.get(k) for k in BINDING_KEYS),"execution_binding")
    hash_value(install["invocation_sha256"])
    members = c["members"]
    require(set(members)=={"original","dataset.json","launch.json"} and
            members["original"]["sha256"]==rel["raw_sha256"] and
            members["dataset.json"]["sha256"]==rel["dataset_sha256"],"custody_members")
    hash_value(members["launch.json"]["sha256"])
    require(all(e.get(k)==rel[k] for k in ("request_sha256","dataset_sha256","raw_sha256")),
            "relation_binding")
    for k in ("request_sha256","dataset_sha256","raw_sha256"):
        hash_value(rel[k])
    t,r = e["terminal"],e["resources"]
    require(e["unit"]=="geophysics-profile-"+job+".service" and e["launch_attempted"] is True and
            e["failure"] is None and e["stop_reason"] is None and e["extinction"]=="proved" and
            e["guardian_status"]=="complete" and e["originals_reverified"] is True and
            e["held_inputs_state"]=="declared_copies_removed" and
            e["host_admission"] is False and e["cpu_accounting_admitted"] is False,"execution_outcome")
    require(t["ExecMainStatus"]=="0" and t["Result"]=="success" and t["MainPID"]=="0" and
            t["ControlGroup"]=="" and r["exact_group_removed"] is True,"unit_extinction")
    require(r["hard_writable_scratch_bytes"]==64*1024**2 and
            number(r["sampled_unit_rss_peak_bytes"]) <= 2*1024**3 and
            number(r["kernel_memcg_peak_bytes"]) <= 2*1024**3 and
            number(r["unit_rss_samples"]) > 0 and number(r["memcg_reads"]) > 0,"resource_binding")
    events = dict(line.split() for line in r["memory_events"].splitlines())
    require(all(events.get(k)=="0" for k in ("oom","oom_kill","oom_group_kill")),"memory_events")
    scratch_keys = {"sampled_scratch_peak_bytes","scratch_samples"}
    present = scratch_keys & set(r)
    require(not present or present==scratch_keys,"scratch_sample_pair")
    scratch = None
    if present:
        scratch = r["sampled_scratch_peak_bytes"]
        require(type(scratch) is int and 0 < scratch <= r["hard_writable_scratch_bytes"] and
                type(r["scratch_samples"]) is int and r["scratch_samples"] > 0,"scratch_samples")
    cpu = None
    if "unit_cpu" in r:
        u = r["unit_cpu"]
        require(type(u) is dict and set(u)=={"schema","unit","source","scope","usage_ns","final"} and
                u["schema"]=="geophysics.profile-unit-cpu/v1" and u["unit"]==e["unit"] and
                u["source"]=="systemd-CPUUsageNSec" and u["scope"]=="unit_and_descendants" and
                u["final"] is True and type(u["usage_ns"]) is int and 0 < u["usage_ns"] < 2**63,
                "unit_cpu")
        cpu = u["usage_ns"]
    retained = e["retained"]
    require(set(retained)=={"result.json","stderr.txt"},"retained_members")
    for v in retained.values():
        hash_value(v["sha256"])
        require(type(v["bytes"]) is int and 0 <= v["bytes"] <= 32*1024**2,"retained_size")
    return dict(job_id=job,method=rel["method_id"],rss=r["sampled_unit_rss_peak_bytes"],scratch=scratch,cpu=cpu,
                scratch_samples=r.get("scratch_samples"),
                retained=sum(v["bytes"] for v in retained.values()),wall=number(e["wall_seconds"]))


def complete(qualification_raw, expected_sha, revision, config_sha, records):
    require(sha(qualification_raw)==hash_value(expected_sha),"qualification_digest")
    q = decode(qualification_raw)
    c = q["controller"]
    require(q["sandbox_controls"]==CONTROLS and c["mode"]=="qualified-runs" and
            c["revision"]==revision and c["configuration_sha256"]==config_sha and
            c["host_admission"] is False,"qualification_binding")
    w = c["worker"]
    require(w["schema"]=="geophysics.profile-host-worker/v1" and w["revision"]==revision and
            w["configuration_sha256"]==config_sha and w["worker_controls"]==CONTROLS and
            w["owner_isolation"] is True and w["host_admission"] is False and
            w["cpu_accounting_admitted"] is False,"worker_binding")
    jobs = w["jobs"]
    require(type(jobs) is list and len(jobs)==40 and len(records)==40 and
            len({identifier(j["job_id"]) for j in jobs})==40 and
            {j["job_id"] for j in jobs}==set(records),"nominal_count")
    for j in jobs:
        r = records[j["job_id"]]
        require(j["method"]==r["method"] and j["unit_rss_peak_bytes"]==r["rss"] and
                j["retained_bytes"]==r["retained"] and j["scratch_hard_limit_bytes"]==64*1024**2 and
                number(j["wall_seconds"])+5 >= r["wall"],"job_measurement")
        hash_value(j["result_sha256"]);hash_value(j["bundle_sha256"])
        if r["scratch"] is not None:
            require(j.get("sampled_scratch_peak_bytes")==r["scratch"] and
                    type(j.get("scratch_samples")) is int and j["scratch_samples"]==r["scratch_samples"],"job_scratch")
        else:
            require("sampled_scratch_peak_bytes" not in j and "scratch_samples" not in j,"job_scratch")
        if r["cpu"] is not None:
            require(type(j.get("unit_cpu_ns")) is int and j["unit_cpu_ns"]==r["cpu"],"job_cpu")
        else:
            require("unit_cpu_ns" not in j,"job_cpu")
    sampled = [r["scratch"] is not None for r in records.values()]
    require(all(sampled) or not any(sampled),"mixed_scratch_evidence")
    cpu_sampled = [r["cpu"] is not None for r in records.values()]
    require(all(cpu_sampled) or not any(cpu_sampled),"mixed_cpu_evidence")
    summaries = {}
    for method in METHODS:
        rows = [j for j in jobs if j["method"]==method]
        require(len(rows)==20,"method_count")
        summary = dict(p95_wall_seconds=p95([j["wall_seconds"] for j in rows]),
                       p95_unit_rss_bytes=p95([j["unit_rss_peak_bytes"] for j in rows]),
                       p95_retained_bytes=p95([j["retained_bytes"] for j in rows]))
        if all(sampled):
            summary["p95_sampled_scratch_bytes"] = p95([j["sampled_scratch_peak_bytes"] for j in rows])
            require(summary["p95_sampled_scratch_bytes"] < .7*64*1024**2,"scratch_p95_limit")
        if all(cpu_sampled):
            summary["p95_unit_cpu_ns"] = p95([j["unit_cpu_ns"] for j in rows])
        require(summary==w["summaries"][method] and summary["p95_wall_seconds"]<420 and
                summary["p95_unit_rss_bytes"]<.7*2*1024**3 and
                summary["p95_retained_bytes"]<.7*64*1024**2,"p95_limits")
        summaries[method] = summary
    require(number(w["minimum_host_available_bytes"]) >= (2048+512+1024)*1024**2 and
            number(w["minimum_host_free_bytes"]) >= 64*1024**2 and
            number(w["parent_rss_peak_bytes"]) < 512*1024**2,"headroom")
    return summaries


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","configuration","binding","custody"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("manifest","configuration","binding"):
        p.add_argument("--"+name+"-sha256",required=True)
    p.add_argument("--revision",required=True)
    p.add_argument("--qualification",type=Path)
    p.add_argument("--qualification-sha256")
    p.add_argument("--require-resource-accounting",action="store_true",
                   help="refuse qualification without complete per-job scratch and unit CPU evidence")
    a = p.parse_args()
    require(bool(a.qualification)==bool(a.qualification_sha256),"qualification_pair")
    m,c = bound_inputs(sealed(a.manifest,1024**2),a.manifest_sha256,
                       sealed(a.configuration,65536),a.configuration_sha256,
                       sealed(a.binding,65536),a.binding_sha256,a.revision)
    require(a.custody.is_absolute(),"custody_directory")
    for directory in (a.custody,*a.custody.parents):
        info = directory.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid==0 and not info.st_mode & 0o022,
                "custody_directory")
    records = {}
    for path in sorted(a.custody.glob("*.receipt.json")):
        job = identifier(path.name.removesuffix(".receipt.json"))
        require(job not in records and len(records)<40,"receipt_count")
        records[job] = record(job,sealed(a.custody/(job+".custody-intent.json"),65536),
            sealed(a.custody/(job+".custody.json"),65536),sealed(path,65536),m,c,a.configuration_sha256)
    result = dict(schema="geophysics.profile-host-audit/v1",revision=a.revision,
                  verified_receipts=len(records),host_admission=False,production_activated=False)
    if a.qualification:
        result["summaries"] = complete(sealed(a.qualification,65536),a.qualification_sha256,
                                       a.revision,a.configuration_sha256,records)
        result["benchmark_verified"] = True
        result["scratch_sampling_verified"] = all(r["scratch"] is not None for r in records.values())
        result["unit_cpu_verified"] = all(r["cpu"] is not None for r in records.values())
    else:
        result["benchmark_verified"] = False
        result["scratch_sampling_verified"] = False
        result["unit_cpu_verified"] = False
    if a.require_resource_accounting:
        require(result["benchmark_verified"] and result["scratch_sampling_verified"] and
                result["unit_cpu_verified"],"resource_accounting_incomplete")
    result["remaining"] = ["peak_scratch_or_accepted_bound","capacity_inventory","crash_recovery",
                           "resource_interventions","upper_malformed","split_runner_acceptance",
                           "integrated_release"]
    print(json.dumps(result,sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError,KeyError,TypeError,OSError,AttributeError,OverflowError):
        print("profile_host_evidence_refused",file=sys.stderr)
        sys.exit(2)
