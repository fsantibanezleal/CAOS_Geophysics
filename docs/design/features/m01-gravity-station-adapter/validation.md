# M01 gravity-station adapter adversarial validation

These checks attack the adapter boundary and confirm that its local execution
does not grant field, host or product acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| GSA-001 | Presented a provider CSV-shaped payload and required scientific-contract refusal. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_001_provider_csv_cannot_enter_scientific_adapter` |
| GSA-002 | Supplied an object with a hostile copy hook and trapped the numerical core. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_002_object_hook_is_rejected_before_core` |
| GSA-003 | Replaced the parent digest and required refusal before the core call. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_003_mismatched_parent_hash_refuses_before_core` |
| GSA-004 | Counted the core invocation and compared the exact inputs and unchanged request. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_004_core_is_called_once_on_unchanged_inputs` |
| GSA-005 | Reapplied the same correction target to an already corrected dataset and required refusal. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_005_reapplying_same_target_refuses` |
| GSA-006 | Declared an unknown height datum and required refusal rather than inferred physics. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_006_unknown_height_datum_is_not_inferred` |
| GSA-007 | Injected an outlier and checked its row/flag and the absence of field/full-method/host acceptance. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_007_outlier_and_false_acceptance_flags_are_preserved` |
| GSA-008 | Raised a private-text exception inside the core and checked the safe adapter error record. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_008_private_exception_text_is_not_returned` |
| GSA-009 | Changed the trusted core fingerprint and required fail-closed behavior. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_009_changed_core_fingerprint_fails_closed` |
| GSA-010 | Returned a modified QC record from the mocked core and required receipt-integrity refusal. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_010_modified_core_result_receipt_refuses` |
| GSA-011 | Replayed valid authored input and verified acceptance remains false for field, method and host. | `tests/numerics/test_gravity_station_adapter.py::test_adversarial_GA_011_forward_only_result_never_authorizes_host_or_field` |

## Scope boundary

Local adapter correctness does not establish eligibility of external field
data, independent main-branch review, transforms, API/worker integration or
whole-product acceptance. See the feature `convergence.md` for those gates.

## Current-source replay: 2026-12-12

The complete `tests/numerics/test_gravity_station_adapter.py` suite passed
101/101 with zero skips under `.venv-pipeline` CPython 3.12.10, Windows x64.
OMP, OpenBLAS, MKL and NumExpr were each limited to one thread. Ruff and
`git diff --check` pass. The run includes the new eleven requirement-linked
attacks plus existing physical parity, resume, bounds, privacy, shadow-module,
result-receipt and lazy-import controls. All inputs remain authored controls;
the acceptance flags remain false for field verification, full M01 and host
approval. Repository-wide SDD still reports 38 other feature records without
structured requirement rows.
