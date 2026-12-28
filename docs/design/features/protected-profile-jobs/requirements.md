# Protected Profile Jobs requirements

Status: planned

Original identifiers follow the original requirement order. Full acceptance remains governed by the feature design and convergence ledger.

Traceability: RP-NNN corresponds to R-P followed by the original sequence number N. The sequence is unchanged.

| ID | Statement | Gate |
| --- | --- | --- |
| RP-001 | WHEN a protected original profile is converted to a dataset, THE service SHALL bind strict supplied metadata and parsed geometry to its exact original hash, owner and project. | `tests/api/test_profile_jobs.py::test_actual_owned_profile_execution` |
| RP-002 | IF supplied units, datum, geometry, rights or original identities disagree with the persisted asset, THEN THE service SHALL reject processing before a native solver runs. | `tests/api/test_profile_jobs.py::test_owned_admission_and_cancellation` |
| RP-003 | WHEN an eligible profile job executes, THE worker SHALL call the actual existing ERT or Dijkstra inverse on the owned original and export its numerical verdict, native cells, predictions, residuals and provenance without substituted results. | `tests/api/test_profile_jobs.py::test_actual_owned_profile_execution` |
| RP-004 | WHILE a profile job is active, THE service SHALL enforce existing ownership, queue, quota, timeout, memory, scratch and cancellation limits. | `tests/api/test_profile_jobs.py::test_owned_admission_and_cancellation` |
| RP-005 | IF a scientific inverse is ineligible, unverified or nonconverged, THEN THE service SHALL retain an inspectable diagnostic result and shall not label the numerical verdict passed. | `tests/api/test_profile_jobs.py::test_failed_science_retains_diagnostics` |
| RP-006 | WHEN an owned result is opened or exported, THE workbench SHALL inspect the same admitted native arrays and source identities, with physical axes, linked selection and matching exported hashes. | `tests/api/test_profile_jobs.py::test_real_passed_report_rejects_forged_numerical_verdict` |
| RP-007 | WHERE profile online execution is enabled, THE release SHALL contain actual ML VPS nominal, upper-bound, malformed and cancellation receipts for the unchanged scientific calculation. | `tests/api/test_profile_jobs.py::test_host_flag_closed_preserves_local_route` |
