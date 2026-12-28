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
or release was activated. Child, launcher and guardian loss, complete resource
accounting, fresh capacity, upper/malformed scientific controls and integrated
release acceptance remain separate gates.
