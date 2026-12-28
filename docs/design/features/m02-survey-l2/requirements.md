# Ordinary submitted-survey L2 requirements

Status: planned
The implementation is partial; the complete current-source and independent acceptance remains open.
The code and test functions named below now exist. The current-source focused
CPU receipt reports 183 passed with no failures, errors or skips; see
[core replay](evidence/core-replay-2026-10-31.md) and its newer external receipt
at `E:\_Datos\CAOS_Geophysics\validation\combined-m02-20261031\core-r2.xml`.
The 24-condition ordinary-L2 matrix has a separate passing receipt for its
recorded source revision; it must be replayed if any pinned source changes.
This does not close the [parent's 19 requirements](../m02-survey-inversion/requirements.md).
[Typed protocol](contract.md), [design](design.md), [controls](validation.md).

| ID | statement | gate |
| --- | --- | --- |
| GL-001 | THE local unit SHALL reject nonexact types/hooks/unknown keys, enforce all metadata/count/storage caps before scans/copies/digests/engines and preserve input arrays and original row identity. | `tests/data/test_gravity_survey_l2.py::test_metadata_first_exact_contract` |
| GL-002 | WHEN normalized observations are admitted, THE unit SHALL bind original source/rights/processing declarations, common metric frame and physical quantities, reject ambiguous correction/unit/datum inputs and never infer field eligibility. | `tests/data/test_gravity_survey_l2.py::test_source_frame_sign_and_processing` |
| GL-003 | IF masks, unknown geometry or duplicate identities violate the ordinary contract, THEN THE unit SHALL retain exclusions/reasons upstream or reject, never impute zeros/NaN scores or silently deduplicate observations. | `tests/data/test_gravity_survey_l2.py::test_masks_missingness_duplicates_and_order` |
| GL-004 | THE inverse SHALL use the unchanged accepted source-bound float64 Geoana operator, physical density/Jacobian units and actual verified geometry, without changing its local geometry-fidelity or frozen prediction tolerances. | `tests/numerics/test_gravity_l2.py::test_real_engine_forward_and_geometry_identity` |
| GL-005 | WHEN positive SD or SPD covariance is supplied, THE unit SHALL use the declared noise units/assumptions, symmetric precision whitening compatible with the pinned Hessian and independent marginal partition scoring, with no guessed SD. | `tests/numerics/test_gravity_l2.py::test_covariance_whitening_hessian_and_marginals` |
| GL-006 | THE unit SHALL use official unhalved L2DataMisfit and explicitly normalized physical-volume smallness/first-derivative WeightedLeastSquares, with factor-two gradient/Hessian and density chain independently verified. | `tests/numerics/test_gravity_l2.py::test_objective_regularization_and_physical_derivatives` |
| GL-007 | WHEN finite signed density bounds/start/reference are supplied, THE unit SHALL preserve their physical units and official bounded optimizer optimum, without implicit positivity, bound clipping of caller input or fallback solver. | `tests/numerics/test_gravity_l2.py::test_bounded_l2_independent_bvls_and_kkt` |
| GL-008 | BEFORE values are delivered, THE planner SHALL allocate deterministic group/block/seed/buffer partitions, reject infeasible count/coverage and expose compact development rows separate from sealed outer observations. | `tests/numerics/test_gravity_l2_selection.py::test_frozen_geometry_blocks_groups_buffers` |
| GL-009 | WHEN candidates are evaluated, THE calibration SHALL retain every fold outcome, use the exact beta grid/effective scaling/tie rule, select only complete converged candidates and retain a failed selected refit without substitution. | `tests/numerics/test_gravity_l2_selection.py::test_exact_candidates_scores_failures_and_refit` |
| GL-010 | WHILE calibration runs, THE unit SHALL remain invariant to absent/poisoned outer values, errors and truth; each fold's fit SHALL not use its validation values, and final evaluation SHALL perform no optimization or all-data refit. | `tests/numerics/test_gravity_l2_selection.py::test_sealed_outer_and_inner_value_leakage` |
| GL-011 | WHEN optimization stops, THE unit SHALL map the pinned official API to the declared KKT/change/null policy, preserve exact accepted/terminal states and distinguish convergence from line-search/CG/stall/iteration/wall failures. | `tests/numerics/test_gravity_l2.py::test_pinned_stopping_null_and_terminal_state` |
| GL-012 | WHEN rank/sensitivity/resolution is reported, THE unit SHALL retain underdetermination/zero columns/coverage/conditional-noise diagnostics and actual nonuniqueness controls without implying density confidence or geological truth. | `tests/numerics/test_gravity_l2.py::test_rank_coverage_nullspace_and_nonclaims` |
| GL-013 | THE local unit SHALL bind exact output/model/prediction/residual/config identities and report unavailable metrics as None, with tamper rejection and independent physics replay rather than fabricated producer/source fingerprints. | `tests/data/test_gravity_survey_l2.py::test_native_result_identity_and_tamper` |
| GL-014 | IF a request exceeds the frozen local projected resource budget or stops under time caps, THEN THE unit SHALL reject or retain nonconvergence without silent coarsening; CPU/GPU/host operational acceptance SHALL require separate measurements. | `tests/numerics/test_gravity_l2_selection.py::test_preflight_caps_and_measured_local_envelope` |
| GL-015 | THE unit SHALL have no application I/O/public callbacks/API/environment mutation, use actual loaded versions plus external trusted-source verification and preserve all parent source/artifact/history bytes. | `tests/numerics/test_gravity_l2.py::test_no_io_hooks_runtime_or_legacy_mutation` |
| GL-016 | WHEN ordinary inverse quality is reviewed, THE reviewer SHALL retain the complete predeclared control matrix, all negative/noise/geometry/model outcomes and untouched sealed scores, never relax thresholds or treat synthetic truth as field. | `tests/numerics/test_gravity_l2_selection.py::test_complete_locked_l2_control_matrix` |
| GL-017 | WHEN the non-null CPU2 IRLS run reaches its approved 20-update epsilon-floor terminal without the existing three-transition test, THE unit SHALL report convergence only when exact state and weights, independently recomputed projected KKT at most 1e-12, and a positive strict-convexity lower bound all replay; all source/request/bounds/operator/beta/epsilon/stage/resource identities SHALL match, with no extra solve/update and unchanged null/reference and three-transition paths. | `tests/numerics/test_gravity_irls_corrected.py` plus source-bound positive-fold controls, complete 24-cell and resource replay, and independent certificate reproduction |

These gates establish local data and ordinary-L2 behavior only. Synthetic
controls are not field evidence. Sparse IRLS candidate selection and refits,
field-source eligibility, authenticated uploaded-data integration, GPU use,
VPS admission, and full-M02/product acceptance remain separate open gates.

## Additive CPU2 terminal-certificate amendment

GL-017 WHEN the non-null CPU2 IRLS run reaches its approved 20-update epsilon-floor
terminal without satisfying the existing three-transition test, THE unit MAY
report convergence only if the exact-state fixed-point certificate in
[`terminal-certificate-amendment-2026-11-02.md`](terminal-certificate-amendment-2026-11-02.md)
replays: stationary zero-iteration final native solve, bitwise-identical weights,
independently recomputed projected-KKT infinity <=1e-12, and a positive strict-
convexity lower bound for the frozen stage objective. All source/request/bounds/
operator/beta/epsilon/stage/resource identities SHALL replay exactly. No extra
solve/update is allowed. Null/reference and pre-existing three-transition paths
SHALL remain unchanged. Any ambiguity or failed invariant SHALL retain failure.

Gate: `tests/numerics/test_gravity_irls_corrected.py` plus source-bound positive
fold controls, complete 24-cell and resource replay, and independent certificate
reproduction. The focused tests alone do not close GL-017 or establish method,
scientific, or product acceptance.
