# Measuring bounded methods on the actual ML VPS

The operating amendment supersedes this historical runner's arbitrary 30% whole-host criterion with measured release/project/job disk and memory budgets. The retained runner and its old failed receipts still use their frozen policy; they are not current cutover authority. No SMTP or off-host backup prerequisite applies to the owner-tested local-account deployment. Scientific/resource/ownership/browser gates remain required.

This is an operational guide for the approved single-VPS design, not a second deployment. The runner never edits public nginx, production accounts/data, DNS or Pages. Do not enable online methods from a Windows receipt or a green structural check.

## Isolated setup and invocation

A root operator installs the reviewed committed sources into a new immutable directory `/opt/fasl-admission/geophysics/<run-id>`, records the Git revision in `admission-source-revision.txt`, creates an isolated `.venv` there and installs `requirements-api.txt` plus `requirements-dev.txt`. Run `pip check`; capture installed versions and absence of Torch. Never share a production environment or download source data during measurement. The M03 gate uses the explicitly authored 40-row planar magnetic control; actual field cases are separate evidence gates.

Invoke the server-only script from that immutable checkout:

```bash
bash scripts/server_mt_admission.sh mt-20261003-<revision>
```

The M03 child-process admission uses the same immutable-source and isolated-
runtime preparation. Give its run ID a unique value of 8–64 lowercase letters,
digits or hyphens, record the exact Git revision, and invoke:

```bash
bash scripts/server_m03_admission.sh m03-<date-and-revision>
```

The runner is root-operated only to install/launch the transient sandbox; pytest
and all numerical jobs execute as systemd `DynamicUser`. The isolated test flag
is set only inside that transient service. It makes twenty fresh authenticated
submissions using authored planar-control bytes, verifies each canonical source
hash, terminal job and export, and records nearest-rank p95 wall/RSS/scratch,
parent-plus-child sampled RSS, host memory/disk headroom and authenticated
in-process read latency. The raw success or failure receipt is written inside
the transient systemd `StateDirectory`; archive that receipt outside the repo
with unit properties and dependency/source receipts before review. This gate is
not the production service, the browser workflow or field-data qualification.
It intentionally does not make Charleston or any other synthetic control count
as real-survey validation. `MemoryMax=2G` and the method's admitted preflight
limits stay unchanged; any failure is retained for diagnosis rather than
raising limits or enabling M03 online.

The transient service uses `DynamicUser` and a `StateDirectory` with mode 0700. Source and venv are read-only under `ProtectSystem=strict`; only systemd private state and private temporary storage are writable. `PrivateNetwork` prevents external connections and no HTTP listener opens. Inspect actual unit properties and cgroup peak memory; intended directives alone are not evidence that the host applied them. The service has a 2 GiB memory ceiling, zero swap, two CPU cores maximum, 96 tasks and a 30-minute runtime ceiling. All library thread counts are one. Never broaden bounds to hide a failed admission.

## M02 uploaded ordinary-L2 child lane

M02 uses a separate CPU child environment because its SimPEG runtime has a different pinned pandas stack from the API/MT environment. Stage the registered CPython 3.12.16 runtime using `scripts/stage_python_runtime.py`, create `.venv-gravity` from that interpreter, install only `requirements-gravity-runtime.txt`, run `pip check`, and run `scripts/verify_gravity_linux_runtime.py`. Install the API, test and Choclo oracle requirements in `.venv`; record both interpreter and dependency receipts. Use `-B` and `PYTHONDONTWRITEBYTECODE=1` for all setup commands so pip cannot mutate the base interpreter receipt. The exact gravity child interpreter is passed to the isolated test through `GEOPHYSICS_TEST_GRAVITY_PYTHON`.

From a committed immutable admission checkout, invoke:

```bash
bash scripts/server_gravity_l2_admission.sh g2-<date-and-revision>
```

This executes the authenticated upload, dataset creation, M02 eligibility check, isolated ordinary-L2 solve, two parameter variants, exported-model forward replay and independent Choclo response check. The fixed control is an authored synthetic 12-by-12 station survey generated from one prism. It qualifies this bounded uploaded-solver/runtime path only; it does not establish recovery of field geology, arbitrary survey coverage, the full M02 method ladder, population resource limits, or release acceptance. The runner applies the same non-root `DynamicUser`, strict read-only source, private network and temporary state, 2 GiB memory/zero-swap, two-core and 30-minute service bounds as the MT runner. It does not edit the online M02 feature flag or any production account, service, database, DNS or release.

The Linux CPython 3.12.16 candidate passed this uploaded control and the focused M02 numerical/API suite on the ML VPS on 2026-11-06. Exact runtime hashes, measured bounds, test counts and remaining acceptance limits are recorded in [the M02 actual-host receipt](../validation/actual-host-admission-m02-2026-11-06.md). This does not pass full M02 or release admission.

## Measurements and failure controls

The distribution test runs twenty fresh nominal M05 attempts and twenty M06 attempts, retaining every job's exact preflight, inputs, request/result hashes and measured wall/RSS/scratch. Separate isolated API stores per method respect the unchanged 30-jobs/IP/hour limit: M05 makes twenty submissions, M06 makes one prerequisite QC plus twenty inverses. The original analytic bytes are identical; database/job identities are distinct. Its nearest-rank p95 must be below 70% of each respective method ceiling. A 50 ms monitor measures parent-plus-child RSS, host available memory and disk. During the run, measured memory headroom must cover the configured worker, API and bootstrap-controller reservations; measured disk headroom must cover one configured job's scratch budget. These are explicit byte budgets, not whole-host percentages. The receipt marks candidate-release, retained-release and existing-project sizes as excluded from this in-process sample. The separate pre-cutover capacity inventory must measure the candidate bundle, current release plus two rollbacks, existing project bytes, job scratch and service memory reservations, then pass `verify_single_vps_release.validate_capacity`. Its free-space value already reflects bytes currently stored on that filesystem, so retained releases and projects are not subtracted a second time. The process tree includes the TestClient API, worker and child, not other production services. Their load nevertheless affects measured available capacity. This sample is one nominal sounding, not a general scientific-data throughput claim.

While the real numerical child runs, authenticated reads are timed. These are **TestClient application** reads, not public nginx/TLS/network latency. A p95 below one second is the harness threshold; whole-site external responsiveness is a separate cutover gate. The nominal, exact-byte/dimension upper and malformed matrix is rerun on Linux through real child processes. Preserve all successful bundles and failed logs.

The real crash test sends `SIGKILL` to a separate worker parent after observing its actual `app.mt_compute` child. Closed-stdin protection must stop the orphan. Normal recovery records `worker_interrupted`, with no result. The existing conservative policy intentionally refuses unknown interrupted staging; an **operator** inspects and moves the exact harness stage into a retained quarantine before retry. This is not unattended crash recovery. Hashes before/after must match. Timeout, cancel, scratch and RSS fault-injection controls separately verify durable failure and no orphan. Never claim that those instrumented controls are independent scientific solves.

Linux `RLIMIT_AS` bounds mapped address space, whereas sampled RSS measures resident memory. `RLIMIT_FSIZE` bounds one file, whereas the worker counts total snapshot/cache/stderr/result scratch. Native dependency imports must fit both actual policies. A failure during imports is a failed admission, not permission to remove the limit.

## Evidence and activation boundary

Retain private raw JSON receipts, five benchmark ZIPs, server test output, applied service properties, immutable source revision, dependency report and host before/after capacity snapshots. Download into ignored `data/raw/host-admission/<run-id>/`; commit a sanitized measured summary and exact receipt hashes. Never commit private test-account databases, mail capture or authentication material.

Passing these bounded tests does not pass full R-017. Integrated numerical/data method gates, actual job/capacity/ownership/security measurements, public HTTPS/SNI, hydrated EN/ES browser views and same-origin rollback/cutover are still required. The secondary publication is already withdrawn and must stay absent. A local application read test cannot establish those observations. Retain current plus two rollback releases; actual deployment receipts remain private management records.

Primary semantics: [Python resource](https://docs.python.org/3/library/resource.html), installed systemd 255 `systemd.exec` and `systemd.resource-control` manuals, [approved SDD](../design/SDD.md), [online MT contract](../data-contract/02_online-edi-mt.md). Upstream freedesktop manual access returned 403 during this review; installed host manuals were read directly instead.
