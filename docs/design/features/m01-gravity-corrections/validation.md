# M01 gravity-corrections adversarial validation

Local acceptance map for the correction unit. Gates exercise authored controls
or hostile metadata; they do not upgrade the full field method or online
service.

| requirement | adversarial check | gate |
| --- | --- | --- |
| GPC-001 | Tampered the recorded output digest before resuming and required lineage verification to refuse. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_001_tampered_lineage_refuses_replay` |
| GPC-002 | Supplied latitude outside the physical interval and required refusal before normal-gravity evaluation. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_002_invalid_latitude_cannot_enter_normal_gravity` |
| GPC-003 | Supplied negative plate density and required a typed refusal instead of a reversed or plausible-looking correction. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_003_nonphysical_plate_density_refuses` |
| GPC-004 | Reapplied the normal reference to an already corrected dataset and required a double-correction refusal. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_004_duplicate_normal_correction_refuses` |
| GPC-005 | Changed the declared height datum to an unsupported ambiguous value and required a field-specific refusal. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_005_unknown_station_metadata_refuses` |
| GPC-006 | Declared orthometric heights but omitted the per-station geoid undulation and required refusal. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_006_orthometric_input_without_geoid_refuses` |
| GPC-007 | Labeled a total topographic effect as a residual-to-plate input and required refusal. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_007_total_terrain_effect_cannot_masquerade_as_residual` |
| GPC-008 | Added an extreme station anomaly and checked it was flagged while its row remained in the result with no exclusions. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_008_qc_outlier_is_flagged_not_dropped` |
| GPC-009 | Pre-created the export destination with an owner marker and required the CLI to refuse without modifying it. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_009_existing_export_directory_is_never_overwritten` |
| GPC-010 | Checked that lesson text and theme-aware SVG retain the required scientific explanation and readable view bounds. | `tests/adversarial/test_gravity_processing_requirements.py::test_adversarial_GPC_010_wiki_diagram_keeps_readable_scientific_contract` |

## Scope boundary

The component has a local synthetic/negative-admission evidence record in
`convergence.md`. It has not passed field-source eligibility, datum/reference
reconciliation, held-out spatial transforms, project/worker integration,
whole-product UX or hosted admission. These remain full-M01 blockers.

## Current-source replay: 2026-12-12

On the current task branch, `.venv-pipeline` (CPython 3.12.10, Windows x64)
ran the complete existing gravity-processing suite with the ten adversarial
checks: 37 passed, zero failed, and one explicit skip. The skipped
author-archive negative admission control requires the external
`M01_PRINCIPAL_FACT_ARCHIVE` source, which is not configured in this checkout;
no synthetic substitute was used. OMP, OpenBLAS, MKL and NumExpr were each
limited to one thread. Ruff passed for the new adversarial module. The product
SDD gate has no findings for this feature; the repository-wide gate still
reports 40 other feature requirement files without structured rows.
