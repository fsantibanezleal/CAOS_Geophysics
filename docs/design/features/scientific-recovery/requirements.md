# Scientific Recovery requirements

Original identifiers follow the original requirement order. Full acceptance remains governed by the feature design and convergence ledger.

Traceability: RS-NNN corresponds to R-S followed by the original sequence number N. The sequence is unchanged.

| ID | Statement | Gate |
| --- | --- | --- |
| RS-001 | THE potential-field solver SHALL whiten data and apply a documented spatial prior, with tradeoff selection independent of test truth. | `tests/test_recovery.py::test_sigma_changes_inverse_and_final_state_is_exact` |
| RS-002 | THE evaluation SHALL report active and withheld errors, zero/initial baseline ratios, support and depth errors, and vector-direction errors where applicable. | `tests/test_recovery.py::test_evaluation_rejects_perfect_data_but_failed_model` |
| RS-003 | WHEN FWI is run, THE solver SHALL use Hz-defined continuation, preserve model/loss state identity and evaluate nominal recovery against the starting model. | `tests/test_recovery.py::test_independent_magnetic_prism_and_vector_convention` |
| RS-004 | THE MT comparisons SHALL share objective normalization and physical bounds and pair each recorded model with its evaluated objective. | `tests/test_recovery.py::test_physical_derivatives_and_positive_precision` |
| RS-005 | WHEN an EDI file is supplied, THE pipeline SHALL validate frequencies, complex components, units, uncertainties and orientation, preserve provenance and execute an applicable 1D inversion. | `tests/test_recovery.py::test_sigma_changes_inverse_and_final_state_is_exact` |
| RS-006 | THE PGI method SHALL use an independently fitted multi-property mixture prior and provide both a matched uncoupled baseline and a mismatched-prior control. | `tests/test_recovery.py::test_gmm_fit_independent_repeatable_and_gradient` |
| RS-007 | THE uncertainty workflow SHALL execute seeded ensembles and report conditioning, coverage and calibration without asserting posterior validity for bootstrap samples. | `tests/test_recovery.py::test_conditional_ensemble_repeats_and_does_not_claim_posterior` |
| RS-008 | THE learning comparison SHALL use identical noisy observations and identical column targets for classical and neural methods, and publish held-out errors and detection confusion. | `tests/test_recovery.py::test_gmm_fit_independent_repeatable_and_gradient` |
| RS-009 | WHEN comparing target and reconstruction, THE UI SHALL share physical scales and thresholds and expose final versus replay state explicitly. | `tests/test_recovery.py::test_evaluation_rejects_perfect_data_but_failed_model` |
| RS-010 | THE release SHALL distinguish recovered, unresolved, failed and expected-negative-control outcomes using explicit criteria, without hiding missing methods or substituting data fit for recovery. | `tests/test_recovery.py::test_evaluation_rejects_perfect_data_but_failed_model` |
