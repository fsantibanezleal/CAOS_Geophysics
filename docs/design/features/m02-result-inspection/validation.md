# Focused validation controls

Portable controls do not establish full native, browser, field or host acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| MV-001 | Execute test_full_replay_rejects_rehashed_failed_score_before_projection focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_01` |
| MV-002 | Execute test_archive_bytes_gate_and_exact_actual_frame focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_02` |
| MV-003 | Execute test_legacy_irls_fit_references_project_without_upgrading_policy focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_03` |
| MV-004 | Execute test_projection_replays_then_returns_actual_frame_and_development_only focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_04` |
| MV-005 | Execute test_archive_bytes_gate_and_exact_actual_frame focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_05` |
| MV-006 | Execute test_full_replay_rejects_rehashed_failed_score_before_projection focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_06` |
| MV-007 | Execute test_projection_replays_then_returns_actual_frame_and_development_only focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_07` |
| MV-008 | Execute test_projection_replays_then_returns_actual_frame_and_development_only focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_08` |
| MV-009 | Execute test_archive_bytes_gate_and_exact_actual_frame focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_09` |
| MV-010 | Execute test_corrected_cpu2_pool_projection_keeps_phase_and_stage_semantics focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_10` |
| MV-011 | Execute test_projection_replays_then_returns_actual_frame_and_development_only focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_11` |
| MV-012 | Execute test_legacy_irls_fit_references_project_without_upgrading_policy focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_12` |
| MV-013 | Execute test_full_replay_rejects_rehashed_failed_score_before_projection focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_m02_result_inspection_13` |
