# Physical JSON boundary validation

| requirement | adversarial check | gate |
| --- | --- | --- |
| PJB-001 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_exact_bytes_and_native_return` |
| PJB-002 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_actual_raw_byte_boundary` |
| PJB-003 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_scanner_bounds_before_materialization` |
| PJB-004 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_strict_grammar_encoding_duplicates_and_nonfinite` |
| PJB-005 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_numeric_unicode_semantics_and_integer_bounds` |
| PJB-006 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_canonical_precount_and_scientific_vectors` |
| PJB-007 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_exact_root_metadata_and_station_contract` |
| PJB-008 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_exact_history_shapes_without_numerical_replay` |
| PJB-009 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_safe_typed_errors_and_no_decoder_context` |
| PJB-010 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_stdlib_only_no_io_hooks_or_global_changes` |
| PJB-011 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_structural_acceptance_is_not_scientific_admission`, `tests/data/test_gravity_station_json.py::test_adversarial_exact_root_metadata_and_station_contract` |
| PJB-012 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_raw_and_supplied_source_hash_domains` |
| PJB-013 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_local_resource_and_legacy_regression_evidence` |
| PJB-014 | Exercise the bounded input and failure cases in the named physical JSON control. | `tests/data/test_gravity_station_json.py::test_adversarial_local_only_scope_and_nonclaims` |
