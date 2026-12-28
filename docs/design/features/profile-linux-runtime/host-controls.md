# Isolated profile host controls

The control lane is an operator-only extension of the protected host runner.
It has a separate account, configuration, narrowly scoped sudo rules, data and
root-owned custody. It does not replace the host-admission lane or production
configuration. The installer refuses existing control files and verifies
isolation from each preceding lane. Only canonical job UUIDs are accepted by
the three fixed supervisor operations.

Prepare a new immutable source tree and science-source tree from the reviewed
revision. Reuse the pinned API and science runtimes and input originals after
verifying their recorded inventories. The control configuration uses a new
`/srv/fasl-data/geophysics-profile-control-<id>` data root and
`/srv/fasl-data/geophysics-profile-control-custody-<id>` custody root.
The account is `geophysics-control-v1`, with no login shell or supplementary
groups. The data directory is account-owned mode 0700. Custody is root-owned,
grouped to the control account, mode 0550. Keep the existing supervisor lock.

Install only the sealed configuration with
`scripts/install_profile_candidate_v1.py --host-control-v1 --sealed-config
<absolute-path> --sha256 <digest>` using root Python `-I -B`. The installer
validates the source and runtime, checks the dedicated account and paths, and
creates the fixed config and three exact supervisor rules exclusively. Never
replace an existing rule or config. Preserve failed custody.

For the r3-based control lane, `scripts/stage_profile_host_control.py` verifies
the sealed r3 source and runtime before creating the new lane. Its stdin is a
gzip-compressed JSON map of base64-encoded committed overlay files. Supply the
independently recorded overlay SHA-256, full overlay commit and new run ID.
It refuses existing targets and preserves partial staging on failure. The
runtime is reused read-only without a second installation. The binding receipt
records the base manifest and every staged source hash.

Run the bound control driver in the fixed-account transient worker described
in [the host runner](host-runner.md), using its restricted filesystem and
private network. The driver requires a fresh database, validates the pinned
configuration and original input hashes, and runs one nominal job per method.
It then exercises queued-owner cancellation, worker loss after observing the
exact science unit, and lowered wall, memory and scratch limits. It uses a
pidfd only for its own spawned worker. Recovery is explicit and verifies
the job's terminal custody before archiving. A failed control stops the
sequence and leaves the evidence intact.

These targeted observations supplement the existing 40-job distribution.
They do not establish a 40-job scratch p95, complete CPU accounting or
release admission. The original r3 receipts remain immutable. Review sampled
scratch limitations and any missing interventions before release.

New successful supervised jobs record the retained systemd unit's final
`CPUUsageNSec` in `resources.unit_cpu`. The record binds the exact unit,
source, scope and final counter. It includes the launcher and all descendants
in that unit, including native work, and excludes the API, worker, root
supervisor and guardian. It does not separate native method CPU from wrapper
CPU or imply nanosecond measurement precision. An unavailable counter fails
the new successful execution. The final read occurs before stopping the unit.
Failed units also retain the final counter when systemd exposes it. An
unavailable failed-unit counter remains absent and never overrides the failure.

Scratch samples measure allocated bytes on the bounded private tmpfs, excluding
separately held inputs. Sampling can miss short-lived allocations and is not
an exact peak. The hard mount capacity remains independently enforced.
The host driver records both measurements per job and computes per-method
p95 values. Use `--require-resource-accounting` with the evidence verifier
to reject legacy or incomplete accounting. Historical receipts remain
readable without these fields and cannot satisfy that gate. Full distribution,
capacity and release acceptance remain separate requirements.
