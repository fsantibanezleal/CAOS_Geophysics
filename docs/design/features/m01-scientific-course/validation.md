# M01 course validation contract

This matrix names executable counterexamples. A passing row means the stated bad condition was rejected or the stated invariant survived a hostile input; it does not certify browser rendering, external data rights, a field source, host admission or full M01 acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| MCS-001 | Attempt to treat authored controls as accepted field data or turn on unapproved methods; verify synthetic lineage and false acceptance remain explicit. | `tests/test_m01_scientific_course.py::test_adversarial_scope_and_acceptance_boundaries` |
| MCS-002 | Supply a parent already corrected and request the same physical correction again; require a double-correction refusal and check the closed-form reference against the independent Somigliana oracle. | `tests/test_m01_scientific_course.py::test_adversarial_reference_height_formula_and_no_double_correction` |
| MCS-003 | Replace the signed supplied-terrain contract with an unsupported kind, mismatched density, unknown height reference or reordered station IDs; require refusal. | `tests/test_m01_scientific_course.py::test_adversarial_datum_plate_and_supplied_terrain_contract` |
| MCS-004 | Remove a required primitive uncertainty, introduce shared covariance and compare root-sum-square propagation with the conservative marginal bound; reject missing uncertainty. | `tests/test_m01_scientific_course.py::test_adversarial_covariance_and_marginal_bound_definitions` |
| MCS-005 | Compare the admitted kernel with 1/r, independent prism forward values and alternative training fits; refute a unique density interpretation. | `tests/test_m01_scientific_course.py::test_adversarial_scalar_kernel_regularization_and_nonuniqueness` |
| MCS-006 | Perturb only outer-heldout observations and verify selected model, masks and alternatives stay invariant while outer evaluation changes. | `tests/test_m01_scientific_course.py::test_adversarial_blocked_training_only_selection` |
| MCS-007 | Probe unsupported continuation cells and masked stations; require null predictions and explicit predicted-minus-observed residuals, while the lesson disclaims downward continuation. | `tests/test_m01_scientific_course.py::test_adversarial_continuation_support_height_and_residual_sign` |
| MCS-008 | Inspect every browser calculation boundary and reject claims that an explanatory scalar control performed an owned physical solve or admitted real data. | `tests/test_m01_scientific_course.py::test_adversarial_explanatory_controls_not_physical_jobs` |
| MCS-009 | Mutate scenario identity, source pins, hashes, byte counts, paths, roles and sizes; require rejection and compare committed artifact bytes with their recorded digests. | `tests/test_m01_scientific_course.py::test_adversarial_recorded_scenario_identity_and_stale_negatives` |
| MCS-010 | Try an absent user file and a result without the exact parent; require no fabricated file, no parent reconstruction and no mutation of the supplied original bytes. | `tests/test_m01_scientific_course.py::test_adversarial_user_file_workflow_and_parent_identity` |
| MCS-011 | Remove either language, equations, citations, a unique physical figure title or theme-aware SVG tokens; require the bilingual lesson/content gate to fail. | `tests/test_m01_scientific_course.py::test_adversarial_bilingual_questions_equations_and_physical_figures` |
| MCS-012 | Replace the shared-shell mount with a local style/font or remove a required lesson mount; require the source integration gate to fail. Rendered keyboard/mobile/theme/direct-route acceptance remains a separate browser receipt. | `tests/test_m01_scientific_course.py::test_adversarial_shared_shell_and_scoped_mount` |
| MCS-013 | Inject wrong units/components, nonfinite coordinates, unsupported height continuation and ineligible-source claims; require refusal and retain field acceptance false. | `tests/test_m01_scientific_course.py::test_adversarial_negative_controls_and_field_gate` |
| MCS-014 | Request producer output over an existing destination or outside its owned root, and present unauthorized host/full-acceptance claims; require refusal and distinct stage verdicts. | `tests/test_m01_scientific_course.py::test_adversarial_stage_authorization_and_nonclaims` |

## Independent execution and source boundaries

The producer command is `tests/test_m01_scientific_course.py --produce-course-records OUTPUT_ROOT`. It requires a fresh absent output below its explicit owned run root, the current five scientific source pins and runtime versions, execution of all three authored control cases, exact export identities and an independent prism comparison. Existing destinations and paths outside that root are rejected. Byte-count, duplicate-key, nonfinite and immutable-original controls remain required. The committed 2026-10-08 bundles retain their original core and transform hashes; the later storage-boundary integration changed only CLI output-path enforcement. Replay admits those exact historical pins and independently compares scientific receipt and arrays without rewriting provenance.

Course records retain `full_method_accepted=false`; the course activates no field source, hosted solver or private job. Explanatory controls, recorded arrays, native local execution, browser interaction, actual-host admission and complete scientific acceptance are distinct evidence.

## Non-substitutable gates

The full browser matrix is `frontend/e2e/m01-scientific-course.spec.ts`: EN/ES, light/dark, desktop/phone, pointer/keyboard, and corrupt-result rejection. The source tests above are not rendered browser acceptance and are not a browser substitute. Actual fresh recipe execution requires an independently retained run receipt. A private field test can run only when MAIN supplies a rights-aware path; no private input is copied into the public repository. These boundaries are release gates, not waived by this local matrix.
