# Focused validation controls

Portable controls do not establish full native, browser, field or host acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| RP-001 | Execute test_actual_owned_profile_execution focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_protected_profile_jobs_01` |
| RP-002 | Execute test_owned_admission_and_cancellation focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_protected_profile_jobs_02` |
| RP-003 | Execute test_actual_owned_profile_execution focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_protected_profile_jobs_03` |
| RP-004 | Execute test_owned_admission_and_cancellation focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_protected_profile_jobs_04` |
| RP-005 | Execute test_failed_science_retains_diagnostics focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_protected_profile_jobs_05` |
| RP-006 | Execute test_real_passed_report_rejects_forged_numerical_verdict focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_protected_profile_jobs_06` |
| RP-007 | Execute test_host_flag_closed_preserves_local_route focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_protected_profile_jobs_07` |
