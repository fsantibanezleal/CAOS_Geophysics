# M04 survey inversion requirements

Status: planned

The M04 survey-inversion vertical remains planned as a whole. Implemented reader,
geometry, candidate, refit, evaluation and bundle components do not satisfy the
complete method, field, user-data, online or release requirements by themselves.
The requirements below preserve the approved scope; their named gates are the
planned acceptance entry points, not evidence that those gates have passed.
Frozen semantics and refusal behaviour are specified in [contracts](contracts.md)
and [algorithms](algorithms.md).

| ID | EARS requirement | Gate |
| --- | --- | --- |
| MI-401 | THE magnetic survey reader SHALL reject excess bytes, tokens, nesting depth, duplicate keys, nonfinite values and closed-schema violations before allocating NumPy arrays or constructing a numerical engine. | `tests/data/test_magnetic_survey_json.py::test_preallocation_closed_protocol` |
| MI-402 | WHEN survey metadata is admitted, THE planner SHALL preserve every original row, identity, declared geometry, QC reason and grouping without thinning or inventing values. | `tests/data/test_magnetic_survey.py::test_original_inventory_and_masks` |
| MI-403 | IF quantity, frame, datum, units, uniform field or correction lineage is ineligible, THEN THE survey SHALL reject modelling with a typed reason and SHALL NOT infer missing metadata. | `tests/data/test_magnetic_survey.py::test_physical_eligibility_and_rights` |
| MI-404 | WHEN geometry is sealed, THE planner SHALL create the exact group/block union, deterministic outer and inner memberships, and unchanged exclusion buffers before loading observations or uncertainties. | `tests/data/test_magnetic_survey.py::test_sealed_geometry_and_value_independence` |
| MI-405 | THE calibrator SHALL fit only declared secondary ENU, linear TMI or exact total-field anomaly using the matching physical component kernel and unit-SI Jacobian. | `tests/numerics/test_magnetic_inverse.py::test_quantity_specific_physics_and_jacobian` |
| MI-406 | WHERE full covariance is provided, THE calibrator SHALL use principal partition covariances, full whitening and full weighted sensitivity norms without diagonal substitution, a nugget or inferred errors. | `tests/numerics/test_magnetic_inverse.py::test_full_covariance_whitening` |
| MI-407 | THE inverse SHALL use a separately accepted M02 optimizer binding with unchanged convergence and certification semantics, without a private gravity constructor or local substitute. | `tests/numerics/test_physical_original_optimizer.py::test_actual_original_full528_firstfold_strong_accuracy` |
| MI-408 | WHEN an L2 model is fitted, THE inverse SHALL record physical susceptibility bounds, q scaling, start and reference models, volume-normalized SimPEG regularization, dimensionless beta, and independently recomputable objective, gradient and KKT diagnostics. | `tests/numerics/test_magnetic_calibration_current.py::test_full528_linear_l2_fold_is_bound_and_exports_only_fit_predictions` |
| MI-409 | WHEN sparse fitting is evaluated, THE inverse SHALL execute actual SimPEG Sparse weights with the frozen positive-epsilon schedule, fixed beta per candidate and independent final fixed-objective stationarity checks. | `scripts/verify_m04_sparse_first_fold.py::verify` |
| MI-410 | WHILE tuning a candidate, THE calibrator SHALL expose only fitting observations and score only predetermined validation rows, without sealed values, truth or masks derived from signal amplitude. | `tests/data/test_magnetic_fit_assembly.py::test_assembles_only_sealed_fit_rows_and_subsets_data_noise` and `tests/data/test_magnetic_fold_score.py::test_scores_only_validation_rows_and_returns_aggregate_metrics` |
| MI-411 | WHEN candidate selection is complete, THE evaluator SHALL predict original eligible rows, retain observed-minus-predicted residuals and evaluate the sealed partition exactly once without retuning. | `tests/data/test_magnetic_outer_evaluation.py::test_outer_evaluation_is_write_once_and_verifiable` |
| MI-412 | THE synthetic validation SHALL distinguish authored acquisition controls from field observations and use independent off-grid Choclo truth, remanent, wrong-field, null, resolution and coverage negatives. | `tests/numerics/test_magnetic_inverse.py::test_independent_case_matrix` |
| MI-413 | IF allocation, convergence, resource or numerical guards fail, THEN THE workflow SHALL preserve a non-success result and SHALL NOT change bounds, buffers, meshes, thresholds or data counts. | `tests/numerics/test_magnetic_calibration_current.py::test_sparse_fold_retains_inner_resource_refusal_without_acceptance` and `tests/numerics/test_magnetic_forward.py::test_memory_error_is_not_success_or_backend_fallback` |
| MI-414 | WHEN a local user runs the tool, THE workflow SHALL execute on the supplied bytes and persist reproducible configuration, model, predictions, residuals, history and hashes without provider downloads. | `tests/data/test_magnetic_survey_cli.py::test_actual_user_bytes_and_reproduction` |
| MI-415 | WHEN a result is exported or re-imported, THE bundle SHALL preserve original inventory, rights, units, masks, partitions, arrays and hashes, enforce bounded safe members, and never publish a partial generation as successful. | `tests/data/test_magnetic_survey_bundle.py::test_roundtrip_and_interrupted_generation` |
| MI-416 | WHILE online admission is unaccepted, THE server SHALL expose eligibility and local/replay recipes without executing an online inverse or labelling replay as computation. | `tests/api/test_magnetic_survey.py::test_owner_job_boundary_and_online_closed` |
| MI-417 | WHEN an accepted magnetic result is selected, THE workbench SHALL link maps, original line samples, observed/predicted/residual data, susceptibility volume and slices, coverage, objective history and applicable residual spectrum by original row IDs. | `frontend/e2e/magnetic-survey.spec.ts::linked_physical_views` |
| MI-418 | THE magnetic wiki and course SHALL explain actual L2/IRLS algorithms, source eligibility, worked local tools, negative results and limitations in EN/ES, with real citations, shared design tokens and figures for both themes. | `scripts/check_magnetic_docs.py::main` and `frontend/e2e/magnetic-theory.spec.ts` |
| MI-419 | THE field evaluation SHALL retain source rights, metadata, full-survey coverage and independently withheld predictive gates without fabricating geology. | `tests/data/test_magnetic_field_cases.py::test_full_source_eligibility_and_holdout` |
| MI-420 | WHEN convergence is reported, THE method SHALL enumerate unresolved optimizer, field, native containment, durability and UI gates without promoting a forward pass into full method acceptance. | `scripts/check_magnetic_method_matrix.py` |

These rows define the planned acceptance surface. A gate returning PASS for one
bounded component does not upgrade `scientific_acceptance`, field validity or
release readiness; those states remain controlled by the versioned convergence
ledger and independent reviews.
