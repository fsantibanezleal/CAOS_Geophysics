# Actual-host admission validation

Each row has a hostile input or prohibited execution condition. Passing a source-level adversarial check confirms only that the guard remains present; Linux/VPS measurements require the explicit runner and preserve their own receipts. No local Windows run can satisfy an actual-host row.

| requirement | adversarial check | gate |
| --- | --- | --- |
| HA-01 | Attempt runner invocation without an immutable run ID or outside the root-installed sandbox; require the source contract to retain both refusals and the restricted systemd path. | `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_host_runner_requires_immutable_run_and_restricted_systemd_execution` |
| HA-02 | Reduce measured free disk or available memory by one byte below candidate-plus-scratch or worker-plus-API-plus-controller needs; submit a stale snapshot; require rejection and preserve the explicit non-measurement return label. | `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_candidate_inventory_rejects_underfunded_capacity_and_stale_data` |
| HA-03 | Duplicate a retained release identity, remove a rollback entry, and inspect the benchmark's Linux/non-root admission guard; reject inventories or copied workstation evidence that cannot represent the required host run. | `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_release_inventory_requires_one_current_and_two_distinct_rollbacks`; `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_host_benchmark_is_explicit_linux_admission_not_a_local_substitute` |
| HA-04 | Kill the worker parent during a child solve and check that an orphan, automatic disputed-stage recovery, missing failure status, or changed preserved-stage digest fails the gate. | `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_parent_crash_gate_preserves_disputed_stage_and_refuses_automatic_recovery` |
| HA-05 | Remove the transient identity, private network, strict filesystem, no-new-privileges, memory bound, source revision, or immutable run-ID checks from either runner; require the contract test to fail. | `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_host_runner_requires_immutable_run_and_restricted_systemd_execution` |
| HA-06 | Remove the explicit public-HTTPS/scientific/non-claim boundary or accidentally restore off-host backup as a release gate; require the guide contract to fail. | `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_host_guide_excludes_release_claims_and_off_host_backup_gate` |
| HA-07 | Remove M03's explicit opt-in, 20-job requirement, or the restricted runner properties; require the adversarial contract to fail before an actual host run is considered. | `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_host_runner_requires_immutable_run_and_restricted_systemd_execution`; `tests/adversarial/test_actual_host_admission_contracts.py::test_adversarial_host_benchmark_is_explicit_linux_admission_not_a_local_substitute` |

## Current evidence boundary

The local adversarial suite checks inventory arithmetic and schema, runner policy, the declared host-only benchmark preconditions, crash-recovery assertions, and guide wording. It does not execute a runner or claim host admission. The latest read-only ML VPS snapshot is recorded in [`../../../validation/actual-host-capacity-readonly-2026-12-12.md`](../../../validation/actual-host-capacity-readonly-2026-12-12.md); it measured capacity but did not run a candidate method. M05/M06 admission receipts from earlier runs are method-scoped and do not qualify other methods or the current release.

The required host execution remains open: candidate bundle and runtime admission for each enabled method class, nominal/upper/malformed controls, measured resource distributions, real parent-crash recovery, integrated HTTPS/browser checks, release hash and rollback. No nginx, DNS, service, release pointer, or activation state is changed by this feature.

## M03 authenticated child admission

The new `scripts/server_m03_admission.sh` runs only from a root-installed
immutable source directory and enables its test-only M03 settings in a transient
`DynamicUser` service with private networking, read-only source, 2 GiB memory,
zero swap, two CPU cores and a 30-minute ceiling. The focused test runs twenty
fresh authenticated job submissions against the same authored 40-row planar
control, samples parent-plus-child RSS and host memory/disk every 50 ms, times
authenticated reads during child execution, verifies source-bound result and
export, reads back the effective cgroup limits and peak plus its private
network-namespace identity, and compares nearest-rank p95 with the configured
method limits. It writes a success or failure receipt directly under systemd's
private persistent `StateDirectory` (outside pytest's automatically cleaned temporary
test directory); the synthetic data, database and mail capture stay in that
state directory and are never committed. No feature flag or production
database is changed. The receipt measures only this small authored control; it
cannot establish Charleston throughput, field accuracy, public HTTPS latency,
cross-device browser performance or whole-product release capacity.
