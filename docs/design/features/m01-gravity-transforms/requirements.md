# M01 local gravity-transform requirements

Status: local transform gates implemented; field, project/worker, browser,
online and complete M01 acceptance remain open. This continuation does not
change accepted correction or transform algorithms.

| ID | EARS requirement | Gate |
| --- | --- | --- |
| GTR-001 | WHEN a transform request is admitted, THE processor SHALL verify corrected-state lineage and preserve original observations, masks, units, datum and geometry without mutation. | `tests/numerics/test_gravity_transforms.py::test_contract_lineage_and_originals` |
| GTR-002 | THE processor SHALL validate the exact deterministic correction receipt, reconstruct known-stage inputs and disclose that recorded runtime metadata does not authenticate its origin. | `tests/numerics/test_gravity_transforms.py::test_full_processing_identity` and `tests/numerics/test_gravity_transforms.py::test_reconstructable_resume_and_python_provenance` |
| GTR-003 | THE transform SHALL use pinned Harmonica EquivalentSources and compare its kernel and upward predictions with independent volume-prism controls on noncentral surveys. | `tests/numerics/test_gravity_transforms.py::test_independent_prism_and_continuation` |
| GTR-004 | WHEN parameters are selected, THE processor SHALL freeze spatial holdout blocks and select from training/validation rows without reading outer-heldout values. | `tests/numerics/test_gravity_transforms.py::test_blocked_selection_no_holdout_leakage` |
| GTR-005 | WHEN maps and errors are exported, THE processor SHALL retain training-only coverage masks, height/depth/damping comparisons, conditioning and declared covariance without extrapolation or geological-confidence claims. | `tests/numerics/test_gravity_transforms.py::test_masks_condition_and_covariance` |
| GTR-006 | IF units, component, datum, geometry, errors, state, resource or continuation assumptions are invalid, THEN THE processor SHALL refuse without mutating inputs or publishing success. | `tests/numerics/test_gravity_transforms.py::test_strong_negative_controls` and `tests/numerics/test_gravity_transforms.py::test_unmet_height_precision_and_resource_rejection` |
| GTR-007 | THE result SHALL distinguish nonunique equivalent-source coefficients from density geology and SHALL retain alternative training fits. | `tests/numerics/test_gravity_transforms.py::test_nonuniqueness_is_not_density` |
| GTR-008 | WHEN a local bundle is exported, THE recipient SHALL receive replayable inputs/results/models/masks/diagnostic figures and hash receipts, and SHALL reject overwrite or malformed requests. | `tests/numerics/test_gravity_transforms.py::test_export_and_paired_scripts` |
| GTR-009 | THE bilingual transform lesson SHALL explain source-linked theory, limits, other-data workflow and exercises with a theme-aware diagram and an open field verdict. | `tests/numerics/test_gravity_transforms.py::test_theory_and_svg` and `tests/numerics/test_gravity_transforms.py::test_committed_scientific_evidence` |

This local transform unit does not close the complete M01 field, spatial
generalization, application or release gates recorded in `convergence.md`.
