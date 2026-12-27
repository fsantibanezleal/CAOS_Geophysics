# Focused validation controls

Portable controls do not establish full native, browser, field or host acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| RHFIX-001 | Execute test_prepare_and_delete_cli focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_ops_host_fixture_01` |
| RHFIX-002 | Execute test_fixture_boundary_rejection focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_ops_host_fixture_02` |
| RHFIX-003 | Execute test_host_orchestration focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_ops_host_fixture_03` |
| RHFIX-004 | Execute test_host_platform_and_binary_guards focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_ops_host_fixture_04` |
| RHFIX-005 | Execute test_host_fixture_guide focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_ops_host_fixture_05` |
| RHFIX-006 | Execute test_selected_archive_actual_api_cli focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_ops_host_fixture_06` |
