# R017 isolated profile host controls, 5029b2fc

The control lane used the source overlay at `5029b2fc105bc32d9e179365c52d8dba884cbb2a`
and the existing r3 runtimes and input originals. The sealed binding SHA-256 is
`cbb6337d13f283afb2e253da0fab8a3ce709e3f895e3ee31a023ca6bcd9eefb0`.
The dedicated control account, data and custody were separate from production.

The initial run stopped at the crash check. Its root receipt
`/var/lib/geophysics-deploy/control-5029b2fc-qualification.json` has SHA-256
`57b5d4e002c95e6a5901073618d61645137faf5e7c53ca4f4594833c3a8063b2`.
Two nominal jobs succeeded with sampled scratch peaks of 147,456 bytes for ERT
and 380,928 bytes for traveltime. Owner cancellation completed. The worker was
killed after observing its science unit, and the guardian proved extinction.
The harness then attempted to read root-only custody as the worker. A resume
verifier moved that read to root and retained the original custody. Two setup
attempts failed before starting a scientific job, with receipts SHA-256
`bafa99cec83cee7afd49d88996fb840797e4b819f5265e89929d789fe6900cd5`
and `f0146f80eb5969411085fad1099663f2632e0b7fb30fcc93f55c6af24880b1d3`.
The second reused a failed transient unit name. Resume now binds unit names to
the overlay hash.

The successful resume receipt
`/var/lib/geophysics-deploy/control-5029b2fc-resume-1199c25afc39.json` has SHA-256
`c0dcf57bb8625244df83e40ad4ee14206c72b7997496a24d9a89da944f620dfd`.
The source-bound verifier checked the root-owned receipts after the isolated
worker completed. The original failed worker became `worker_interrupted`, its
stage was recovered, and one authenticated retry passed numerical and bundle
verification. No nominal matrix was repeated.

| Intervention | Observed outcome |
| --- | --- |
| 60-second wall limit | `job_timeout`, guardian complete and extinction proved. The receipt records `owner_cancel` when the timed-out caller stopped the unit. |
| 128 MiB memory limit | `profile_execution_invalid`, kernel `oom_kill 1`, memcg peak 134,217,728 bytes, extinction proved. |
| 4 KiB scratch limit | `profile_execution_invalid`, hard writable cap and sampled peak both 4,096 bytes, extinction proved. The receipt does not identify a more specific failure cause. |

Each failed intervention was recovered and archived. These are focused controls,
not a new 40-job distribution or a complete scratch p95. No production service
or release was activated. Complete resource accounting, fresh capacity,
upper/malformed scientific controls and integrated release acceptance remain
separate gates.

## Independent process loss

The root-controlled probe at `065d1962` used pidfds after verifying the exact
isolated supervisor and guardian identities. The guardian kill produced
`profile_extinction_unproved` and recovered the failed stage. The launcher kill
also produced `profile_extinction_unproved`; it left no execution receipt.
The manager later showed the exact science unit and guardian scope inactive.
The existing incomplete-recovery path archived that job without admitting
science. Its source-bound root receipts are

- `control-5029b2fc-loss-6fcb77f609f9.json`, SHA-256
  `722ef80af2488b706795419eaaab805363c80dda476d799eec16c49d02a74e50`
- `control-5029b2fc-loss-fb109bab70f1.json`, SHA-256
  `006f82bea52ac11bb04094304fdf27705651a9d62b43b32fd9d630a78337b992`

The child-loss probe at `4ed5de2a` verified the actual post-exec scientific argv
against the root-owned launch packet before signaling its held pidfd. Job
`fad250d2-cf45-46f8-96c7-87500f2cce6d` failed with `profile_execution_invalid`
and its stage was recovered. The root receipt
`control-5029b2fc-loss-8713b21347d5-child.json` has SHA-256
`220e1fcd5a441ae3653267dee2a9acaf2be4f05f2b0a500c6523e0239f052562`.
Earlier probe identity checks refused before signaling. Their interrupted jobs
were recovered without scientific admission, with root receipts
`control-5029b2fc-loss-fb109bab70f1.json` (launcher),
`control-5029b2fc-loss-b12a7ecbc243.json` (SHA-256
`33c8e823a37eafa5b11cfdcc4a2fd0dd6a1d2a89867e1abe46700aaa263cb4e1`), and
`control-5029b2fc-loss-e2779b35dc33.json` (SHA-256
`9ebde9340c00e61d87713bb568331e53571d529ecb5f8c13caeb9ed3106a875d`).
All loss probes ran in the isolated control lane.

The caller-service stop at `4c5be51c` stopped the exact fixed-account worker
service after observing the live scientific child. Systemd reported a clean
stop, so the initial harness incorrectly refused the clean exit. The science
unit and guardian scope subsequently became inactive. The sole interrupted
job `2f18b7ce-8108-447a-8689-961013d59061` was recovered without scientific
admission. The root recovery receipt `control-5029b2fc-loss-ddcbf6b3dc0b.json`
has SHA-256 `5ba76a6e75b543b441f4db5a0529262fdcd80437b146f71f392de4185d6af9c5`.
The original controller journal retains the harness refusal. The probe now
checks the service's stopped state rather than treating exit status as proof.

The delayed-submission manager probe at `e50c8d0f` killed its own launcher
after the real guardian scope was enrolled, waited for the scope to stop, and
submitted a bounded, non-scientific isolated service with the same `BindsTo` and
`After` dependencies. The manager rejected it and no service process started.
This verifies the late dependency boundary, with a deliberately delayed request.
Receipt `control-5029b2fc-delayed-352fb0b7e702.json` has SHA-256
`eef3797e1bc5d43eb823663625336f8e04bf9ff29ce28402b07cf0f4e47f388a`.

## Exact-byte boundary

The isolated run at `661ad0d0` completed one authenticated job for each
method with exactly 1,000,000 original bytes. The fixtures append whitespace
to the pinned originals and preserve the scientific rows. Both numerical
results and exported bundles passed verification, and both original downloads
matched the submitted bytes. One extra byte returned HTTP 413 for each method.
Invalid UTF-8 was rejected by both scientific parsers.

The root receipt `control-5029b2fc-byte-boundary-98cf1c286721.json` has SHA-256
`851d9860a26951fc2abfbcfc86d00a2c2330fef3710db3f3578145eb2bf4cd36`.
Sampled scratch peaks were 147,456 bytes for ERT and 380,928 for traveltime.
These cases establish the byte boundary with unchanged scientific dimensions.
They do not establish maximum sensor or measurement dimensions.

## Remaining release gates

The earlier 40-job r3 run has no complete sampled scratch distribution.
The two new nominal and two byte-boundary cases cannot supply its p95. A
defensible accepted conservative bound or qualifying source-bound measurements
are still needed. Complete native CPU accounting remains unadmitted.

The final immutable release and its exact runtime must be bound and qualified.
Fresh candidate-size, current/rollback and project inventory and service
reservations must pass the 300-second capacity check. Upper-dimensional and
malformed scientific cases beyond these byte controls, integrated ownership,
security, browser, public HTTPS and rollback acceptance remain separate.
No production activation occurred. There is no external permission failure in
these isolated runs. The missing release-specific evidence blocks admission.

## HA-05 sandbox and capacity snapshot

The source-bound binding-only DynamicUser sandbox passed with `cpu.max=200000
100000`, `memory.max=2147483648`, `memory.swap.max=0` and `pids.max=96`.
Its root receipt `control-5029b2fc-sandbox-f01aced69274.json` has SHA-256
`a36ad2c55626e9988abe6f66b885667f46a8bb466c110df3cf94e654ae93ccdd`.
This verifies sandbox controls for the bound source, without launching science
inside the DynamicUser sandbox or activating a release.

At `2026-12-28T09:40:13Z`, the read-only host snapshot reported 18,140,639,232
free disk bytes and 5,186,580,480 available memory bytes. Logical regular-file
bytes for current `20260926235216` were 816,111,047 and for rollbacks
`20260926233737` and `20260926200023` were 816,120,188 and 686,433,273.
The two additional `*-qual` directories are qualification artifacts, not
rollbacks. The entire existing private data root contained 1,384,448 logical
regular-file bytes, excluding links. This is an upper bound on project bytes,
not a separate project inventory. No retained bytes were deducted from free
space again. The snapshot is stale for the 300-second release gate, and the
final candidate size and release-specific reserves were not established.
