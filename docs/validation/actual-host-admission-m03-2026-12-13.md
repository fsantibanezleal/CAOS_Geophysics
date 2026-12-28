# M03 authenticated child admission on the ML VPS

- **Run:** `m03-20261213-bc36512`
- **Source commit:** `bc36512` on `task/geophysics-client-first-completion`
- **Observed:** 2026-12-13 UTC
- **Host:** `ml-fasl-work` (`89.167.4.175`), Linux, CPython 3.12.3
- **Boundary:** isolated CPU/API admission using an authored planar magnetic fixture; no production activation or field-accuracy claim.

## Reproduction and source identity

The focused suite was executed from an immutable, root-staged source directory
under a transient systemd `DynamicUser` unit. Source files were archived from
commit `bc36512`; the isolated venv used the same pinned API/development
requirements already installed for this admission. The staged requirements
SHA-256 values are `d6016b7962d8bb2017a2d07f904735bee8473d96bbc31b26e763645db797a7e4`
and `77c2601f1912b343ba499a97e619991ea73c3462f89758272e39b7a466dd734c`.
`pip check` passed and Torch was absent. The external `pip freeze --all`
inventory is retained with SHA-256
`31fb82546d775b7445e7412aca7eccdc8972575db236097d4a6113894070d58c`.

The successful raw receipt is retained in the device data root as
`m03-host-admission-2026-12-13-bc36512.json`, SHA-256
`808e586e59b99239d318c30eef90fce84eb7ed7f72d8bfc70527d32cfa896690`.
It records each job identity, source/result receipts, code hashes, resource
samples, applied cgroup files, network namespace inodes and the explicit
scientific boundary. No raw test account, database, upload or mail capture is
included in the repository.

The final command ran
`tests/api/test_m03_host_admission.py`,
`tests/api/test_magnetic_compute.py`,
`tests/api/test_magnetic_upload.py` and
`tests/api/test_job_limits.py`: **8 passed** in 47.30 seconds (systemd unit
duration 51.85 seconds). One existing Starlette/httpx deprecation warning was
reported; it did not affect the run.

## Measured result

Twenty new authenticated M03 jobs processed the exact same authored 40-row
source fixture, each with a distinct declared seed. Every job reached
`succeeded`; source SHA-256 was recomputed from original bytes, the held-out
interpolation had supported rows, and the typed export returned successfully.

| Measurement | Result | Gate |
| --- | ---: | --- |
| Jobs | 20 / 20 succeeded | all job and export receipts verified |
| p95 job wall time | 1,195 ms | < 420,000 ms (70% of 600 s limit) |
| p95 worker peak RSS | 83,341,312 bytes (79.5 MiB) | < 1,503,238,553 bytes |
| p95 per-job scratch | 11,888 bytes | < 187,904,819 bytes |
| p95 authenticated in-process read latency | 57.65 ms | < 1,000 ms |
| sampled parent-plus-child RSS peak | 264,798,208 bytes | descriptive; shared pages can be counted repeatedly |
| minimum host `MemAvailable` | 5,167,120,384 bytes | ≥ 3,758,096,384-byte worker/API/controller reservation |
| minimum host free disk | 24,691,802,112 bytes | ≥ 268,435,456-byte one-job scratch budget |
| minimum memory above stated reservations | 1,409,024,000 bytes | positive |

The test read the effective controls from its own cgroup: `memory.max` =
2,147,483,648; `memory.high` = 1,610,612,736; `memory.swap.max` = 0;
`cpu.max` = `200000 100000`; `pids.max` = 96; cgroup `memory.peak` =
91,664,384 bytes. The test process network namespace inode differed from the
host inode captured by the root runner (4,026,532,808 versus 4,026,531,840).
These readbacks confirm the configured 2 GiB/zero-swap/two-core sandbox and
private network namespace were applied during the measurement.

`systemd-run`'s post-exit summary reported a 588 KiB memory peak, which is
inconsistent with the in-service cgroup `memory.peak` and process-tree samples.
That summary is not used as the memory result; the receipt records the direct
cgroup read and sampled process-tree value. Do not combine process-tree RSS
(which may count shared pages more than once) with cgroup resident memory.

## Attempts and corrections

Earlier attempts did not qualify the host gate and are excluded from the
successful receipt: the first curated archive omitted a scripts helper; the
second omitted an imported `data-pipeline` source module; a subsequent
readback attempt tried to inspect host PID 1 from inside the private network
namespace and was correctly denied. The final archive includes the complete
`app/`, `data-pipeline/`, and required helper closure; the root runner supplies
the host namespace inode without exposing host `/proc` to the isolated job.
Another early successful 20-job test wrote its JSON under pytest's temporary
directory, which pytest removed; it established execution only, not retained
auditable evidence, and is not counted here.

## Acceptance boundary

This closes only the measured M03 authenticated CPU-child/resource subgate for
the authored planar fixture on this VPS. It does not qualify a public field
survey, Charleston assets, magnetic geological interpretation, arbitrary
survey scale, GPU execution, browser devices, public HTTPS latency, production
ownership/security, current-plus-two-rollback release capacity, rollback, or
the full R-007/R-017 release gate. M03 online activation remains disabled.
The public app remains the previously deployed release until complete product
acceptance.
