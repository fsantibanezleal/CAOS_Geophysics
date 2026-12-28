# M01 ordinary gravity-station adapter requirements

Status: local adapter gates implemented; independent main review, field,
service, online and complete M01 acceptance remain open. The adapter retains
its approved scope and invokes the existing correction core without changing
the scientific method.

| ID | EARS requirement | Gate |
| --- | --- | --- |
| GSA-001 | WHEN a correction request enters the adapter, THE adapter SHALL accept only the exact versioned method/dataset/config/integrity contract and SHALL reject CSV/provider/flag-only payloads and unknown operational variants. | `tests/numerics/test_gravity_station_adapter.py::test_exact_contract_and_unsupported_inputs` |
| GSA-002 | BEFORE copying, hashing or executing a request, THE adapter SHALL reject non-native objects, cycles, nonfinite values and station/depth/node/string/canonical-size overruns without invoking hooks or thinning observations. | `tests/numerics/test_gravity_station_adapter.py::test_bounded_native_request_before_numerics` |
| GSA-003 | WHEN parent/config hashes are supplied, THE adapter SHALL compare exact submitted canonical objects and retain separate submitted and normalized config identities. | `tests/numerics/test_gravity_station_adapter.py::test_exact_input_and_config_identity` |
| GSA-004 | WHEN a valid correction request executes, THE adapter SHALL invoke the existing pinned `process_survey` exactly once on unchanged inputs and return the full core dataset/processing/QC result in a separate versioned envelope. | `tests/numerics/test_gravity_station_adapter.py::test_real_core_parity_preserves_request` |
| GSA-005 | WHEN a known earlier correction state is resumed, THE adapter SHALL retain verified history and parent identity and SHALL reject repeated/backward targets or altered prior values, parameters and hashes. | `tests/numerics/test_gravity_station_adapter.py::test_exact_parent_resume_and_no_double_correction` |
| GSA-006 | THE real-engine output SHALL satisfy documented normal-gravity, height, plate, sign, unit and uncertainty oracles; missing datum/error/instrument facts SHALL be rejected without inventing effects. | `tests/numerics/test_gravity_station_adapter.py::test_formula_sign_and_uncertainty_oracles` and `tests/numerics/test_gravity_station_adapter.py::test_missing_physics_never_guessed` |
| GSA-007 | THE adapter SHALL preserve uncertainty models/components, warnings and reversible QC flags without converting them to covariance, geological confidence, exclusions or transform eligibility. | `tests/numerics/test_gravity_station_adapter.py::test_uncertainty_kind_and_flags_preserved` |
| GSA-008 | IF request/core/environment/result verification fails, THEN THE adapter SHALL emit only the fixed safe error record and SHALL NOT expose exception text, private values, paths or partial scientific results. | `tests/numerics/test_gravity_station_adapter.py::test_safe_errors_do_not_disclose_input` |
| GSA-009 | IF the core fingerprint, imported resolved file, pinned engines or declared runtime differs, THEN THE adapter SHALL fail closed before numerics, including for a preloaded shadow module. | `tests/numerics/test_gravity_station_adapter.py::test_runtime_and_core_pin_fail_closed` |
| GSA-010 | WHEN a result is returned, THE adapter SHALL verify core receipt invariants and bind request, result, config, output, module and engine identities while preserving known keys and false acceptance declarations. | `tests/numerics/test_gravity_station_adapter.py::test_result_receipt_integrity` |
| GSA-011 | THE adapter SHALL not perform user-directed file, network, subprocess, storage, log, API, registry, worker or field-acquisition actions and SHALL not authorize a host. | `tests/numerics/test_gravity_station_adapter.py::test_pure_boundary_and_false_acceptance` |

The parent correction/transform field, application and hosted acceptance gates
remain governed by the M01 convergence records.
