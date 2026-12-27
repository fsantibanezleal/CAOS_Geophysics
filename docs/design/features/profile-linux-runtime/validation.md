# Focused validation controls

Portable controls do not establish full native, browser, field or host acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| PLR-001 | Execute test_constructor_rejects_identity_privilege_path_source_and_limit_forgery focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_01` |
| PLR-002 | Execute test_complete_tree_policy_refuses_unlisted_or_altered_import_entries focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_02` |
| PLR-003 | Execute test_collected_unit_stop_requires_manager_and_kernel_absence focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_03` |
| PLR-004 | Execute test_rss_sample_includes_exact_unit_members_but_not_departed_member focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_04` |
| PLR-005 | Execute test_fixed_constructor_uses_immutable_relation_and_operator_configuration focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_05` |
