# Incomplete custody candidate validation

Base: 8b76a66101b50fed13f183ec3c8ba35b041b3125.
Pre-code: 23e82f8408f6707fe3c3f1465aaf5ea011ee9076, committed/pushed before code.

Initial focused suite: **353 passed, zero failed/errors/skips, 21.411 seconds**.
It includes the unchanged launch, root recovery, execution receipt, installation
adapter and ownership-v2 controls, new closed incomplete schemas and descriptor,
the real asynchronous archive executor with modeled descriptors/privileged
response, and two real migrated SQLite owned-row checks before privilege.
Ruff and git diff --check pass. No byte/schema edits to profile_execution,
profile_linux_worker, profile_linux_recovery or the shared worker/controller.

Covered authored negatives: missing prelaunch authority/manifest/UUID/plan/scratch,
foreign ownership/configuration/source, wrong wrapper, writable/linked/changed
copies and directories, unknown/nonempty scratch, either active manager or
populated/process-bearing kernel group, fresh extinction failure at each barrier,
root cleanup replay after seven unlink/rmdir cuts, empty/partial ordinary stage,
existing execution receipt/derived result refusal, archive replay after intent,
manifest and rename, bounded records and combined ordinary archive accounting.

Self-review found interrupted-stage-manifest accounting initially excluded that
literal copy from prospective archive usage. The focused negative was run RED
(one failure), then corrected and independently run GREEN, then included in the
353-test final suite. Earlier Windows descriptor-model missing POSIX constants
and unstable modeled root-response identity failures are retained separately;
neither is silently relabelled a product/native success.

Independent parent review identified the helper-lifetime leak after that initial
pin. Pre-code refinements d4b3730/ee8798d preceded the correction. Four actual
ordinary subprocess negatives ran RED, then all four GREEN after mandatory
shielded handle adoption, reap and EOF drain. The expanded fresh suite is
**373 passed, zero failed/errors/skips, 27.109 seconds**, including seven actual
ordinary subprocess/singleton controls: timeout, cancellation, repeated
cancellation, cancellation during creation, cancellation during timeout cleanup,
and two 2-MiB stdout/stderr overflow writers. No privileged helper or science
was invoked in these actual lifecycle tests. Timeout/cancellation still refuse;
they cannot release caller custody until that exact child has exited and streams
drained. No recovery receipt, raw deletion or successful execution is fabricated.

The actual root-record census counts all eight plan/authority/receipt/journal
kinds. Admission reserves six new files including the plan and both possible
recovery journals; individual writes also enforce 256 records, 64 KiB each and
four directories. Old/full/unknown debt is preserved and refused, not upgraded.

This is **portable source validation**, not Linux kernel/manager proof. Parent
qualification must pin the changed eleven-file closure/configuration, allow the
new literal fixed helper operation, kill only the owned observer after durable
prelaunch readiness, independently prove both groups extinct, verify missing
receipt/known copies/unchanged originals, archive/replay/restart without result
promotion, and test false authority/live group/replacement refusal on Linux.
M01 must integrate the distinct descriptor and common all-writer lease before
original deletion; unknown integration must remain fail-closed. Historical debts
without the new authority are not rewritten or adopted. No activation performed.


# Focused validation controls

Portable controls do not establish full native, browser, field or host acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| PIC-001 | Execute test_prelaunch_authority_matches_terminal_without_mutating_or_relabelling focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_01` |
| PIC-002 | Execute test_closed_prelaunch_authority_rejects_forgery focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_02` |
| PIC-003 | Execute test_foreign_installation_or_relation_refuses_before_mutation focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_03` |
| PIC-004 | Execute test_either_kernel_group_must_be_closed_and_empty focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_04` |
| PIC-005 | Execute test_replaced_linked_writable_changed_copy_refuses_before_unlink focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_05` |
| PIC-006 | Execute test_each_cleanup_cut_is_resumable_from_immutable_authority focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_06` |
| PIC-007 | Execute test_prelaunch_partial_and_legacy_debt_refuses_unchanged focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_07` |
| PIC-008 | Execute test_complete_receipt_uses_existing_recovery_only focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_08` |
| PIC-009 | Execute test_fresh_native_counter_path_refuses_either_unproved_group focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_incomplete_custody_09` |
