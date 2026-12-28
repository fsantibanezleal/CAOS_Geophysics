# M04 ordinary induced prism requirements

Status: bounded forward component implemented and locally validated; complete
parent M04 inverse, field, online and release acceptance remain open. This
component is a prerequisite and cannot establish those parent claims.

| ID | EARS requirement | Gate |
| --- | --- | --- |
| MIPR-001 | WHEN a request enters the operator, THE operator SHALL enforce its exact typed schema and metadata caps before scanning values, snapshotting arrays or allocating a kernel. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_01_closed_schema_precedes_snapshot` |
| MIPR-002 | WHEN valid mesh and receiver arrays are supplied, THE operator SHALL preserve ENU metre geometry, x-fast active-cell order, receiver order and caller-owned input state. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_02_permuted_rows_keep_identity` |
| MIPR-003 | IF any receiver lies inside or on the closed full source tensor, THEN THE operator SHALL reject before invoking the physical engine, independent of active cells or susceptibility. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_03_closed_volume_boundary_refuses` |
| MIPR-004 | THE operator SHALL require explicit inducing-field amplitude, positive-down inclination and clockwise-from-north declination, with no inferred or default field values. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_04_missing_field_direction_refuses` |
| MIPR-005 | THE operator SHALL use the pinned SimPEG/Geoana scalar-induced RAM sensitivity backend, float64 sensitivities and one numerical process, and SHALL refuse an unreviewed runtime. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_05_runtime_mismatch_refuses` |
| MIPR-006 | THE operator SHALL expose component flux, projected linear TMI, susceptibility Jacobian and exact magnitude anomaly as distinct quantities and SHALL preserve nonzero tiny-magnitude responses. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_06_tiny_magnitude_is_not_rounded_to_zero` |
| MIPR-007 | THE physical controls SHALL reject a changed field convention and retain independent physical-kernel and quadrature comparisons under the frozen tolerances. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_07_field_change_changes_response` |
| MIPR-008 | WHEN induced interpretation is shown, THE component SHALL retain wrong-field/remanent counterexamples and SHALL NOT label forward agreement as evidence that remanence is absent. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_08_forward_result_does_not_claim_induced_validity` |
| MIPR-009 | IF runtime output shape, dtype, finiteness or ownership is invalid, THEN THE operator SHALL refuse without returning partial results; returned arrays SHALL be independent C-order snapshots read-only at return. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_09_malformed_kernel_refuses` |
| MIPR-010 | WHEN local forward evidence is produced, THE harness SHALL preserve source/runtime boundaries and SHALL NOT promote that evidence to inverse, field, host or product acceptance. | `tests/adversarial/test_magnetic_forward_contracts.py::test_adversarial_P04_10_forward_claims_stay_false` |

The parent M04 inverse and deployment gates are specified in the survey
inversion feature. Passing this bounded component does not satisfy them.
