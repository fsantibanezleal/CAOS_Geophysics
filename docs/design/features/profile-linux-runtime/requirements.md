# Profile Linux Runtime requirements

Original identifiers follow the original requirement order. Full acceptance remains governed by the feature design and convergence ledger.

Traceability: PLR-NNN corresponds to PL followed by the original sequence number N. The sequence is unchanged.

| ID | Statement | Gate |
| --- | --- | --- |
| PLR-001 | THE implementation SHALL satisfy this condition. only a previously admitted running owned ERT/traveltime job can launch the fixed hash-bound interpreter/producer, with its exact raw/dataset/request identities. No executable, environment, path, systemd property or native plugin comes from a browser request. | `tests/ops/test_profile_linux_launch.py::test_constructor_rejects_identity_privilege_path_source_and_limit_forgery` |
| PLR-002 | THE implementation SHALL satisfy this condition. Linux child execution has actual nonroot IDs, empty capabilities, NNP, no network, read-only code/inputs, one CPU, 2 GiB kernel memory charge, zero swap, 64 MiB private hard scratch and 600 s wall limits. Smaller administrative controls do not change numerical parameters. Existing Windows execution remains separately labelled and tested. | `tests/ops/test_profile_linux_launch.py::test_complete_tree_policy_refuses_unlisted_or_altered_import_entries` |
| PLR-003 | THE implementation SHALL satisfy this condition. owner cancellation, caller EOF, launch failure, malformed input and resource exhaustion stop only the exact owned unit. No passed result is published before extinction, complete retained-member verification and ordinary transactional publication. Failed/uncertain files remain recoverable. | `tests/ops/test_profile_linux_launch.py::test_collected_unit_stop_requires_manager_and_kernel_absence` |
| PLR-004 | THE implementation SHALL satisfy this condition. the worker integrates the measured child receipt without substituting memcg charge for RSS, soft file-size observations for hard quotas, or root observer CPU for complete native method CPU admission. | `tests/ops/test_profile_linux_launch.py::test_rss_sample_includes_exact_unit_members_but_not_departed_member` |
| PLR-005 | THE implementation SHALL satisfy this condition. actual queued API/worker runs, cancellation/crash/resource interventions, owner isolation and result export are required on the private VPS candidate. The earlier direct private engine qualification alone cannot enable production. | `tests/ops/test_profile_linux_launch.py::test_fixed_constructor_uses_immutable_relation_and_operator_configuration` |
