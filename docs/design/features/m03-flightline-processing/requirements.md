# M03 mapped flight-line processing requirements

Status: live

The mapped processor is implemented, but this feature file does not assert full
M03 acceptance. Provider-specific processing, independent field validation and
the actual-host gates remain open.

| ID | Requirement | Gate |
|---|---|---|
| MP-001 | THE CSV adapter SHALL require an explicit one-to-one map for projected easting/northing, field value, line ID, flight/tie role, sensor height and unique acquisition order within each line. | `tests/adversarial/test_m03_contracts.py::test_adversarial_csv_mapping_is_not_inferred` |
| MP-002 | THE request SHALL require source digest, citation, rights, processing state, measured quantity, value unit, sensor-height reference, CRS and projected metric coordinates. | `tests/adversarial/test_m03_contracts.py::test_adversarial_incomplete_physical_provenance_is_refused` |
| MP-003 | WHEN height QC flags an outlier, THE processor SHALL retain its observation and SHALL NOT apply a correction. | `tests/adversarial/test_m03_contracts.py::test_adversarial_height_flag_does_not_delete_or_correct_sample` |
| MP-004 | THE holdout SHALL partition complete flight lines, keep line identities disjoint, and exclude tie lines from fitting. | `tests/adversarial/test_m03_contracts.py::test_adversarial_split_never_leaks_samples_or_ties` |
| MP-005 | THE held-out score SHALL use only finite fit-supported predictions and SHALL report support count and coverage separately from error. | `tests/adversarial/test_m03_contracts.py::test_adversarial_unsupported_holdout_is_not_scored_as_zero` |
| MP-006 | THE grid SHALL preserve physical axes and an explicit support mask; unsupported cells SHALL NOT be presented as measured values. | `tests/adversarial/test_m03_contracts.py::test_adversarial_grid_keeps_unsupported_cells_masked` |
| MP-007 | IF duplicate fit coordinates occur, THE processor SHALL reject them rather than silently averaging measurements. | `tests/adversarial/test_m03_contracts.py::test_adversarial_duplicate_fit_coordinates_are_rejected` |
| MP-008 | THE result SHALL leave corrections, provider-grid equivalence, inverse recovery and scientific acceptance unclaimed unless their independent evidence gates pass. | `tests/adversarial/test_m03_contracts.py::test_adversarial_processing_result_keeps_acceptance_claims_false` |
| MP-009 | THE crossover QC SHALL interpolate observations at geometric segment intersections, report signed residuals and aggregate metrics, and SHALL NOT apply tie-line leveling. | `tests/adversarial/test_m03_contracts.py::test_adversarial_tie_offset_is_diagnostic_only` |
| MP-010 | WHEN upward continuation is requested, THE utility SHALL apply the harmonic Fourier transfer to non-affine residuals, preserve the affine plane, bind output coordinates/units/parent hash, report seam diagnostics and reject incomplete support. | `tests/adversarial/test_m03_contracts.py::test_adversarial_continuation_refuses_unsupported_cells` |
| MP-011 | THE public browser lane SHALL run the canonical Python processor locally, preserve user bytes on-device, enforce documented limits and support cancellation without fallback upload. | `tests/adversarial/test_m03_contracts.py::test_adversarial_browser_lane_stays_local_and_bounded` |
| MP-012 | WHEN local results are displayed, THE UI SHALL distinguish measured line paths from extents, render unsupported grid cells as unsupported, separate coverage from error and export provenance/limitations. | `tests/adversarial/test_m03_contracts.py::test_adversarial_view_preserves_mask_and_provenance` |
| MP-013 | THE reviewed Amargosa archive adapter SHALL verify compressed digest, gzip expansion, fixed-width schema and row counts while preserving magnetic-channel identity and coordinate ordering. | `tests/adversarial/test_m03_contracts.py::test_adversarial_amargosa_archive_pins_bytes_and_fixed_width` |
| MP-014 | WHEN Amargosa source segments cluster into physical tracks, THE adapter SHALL select representatives deterministically, preserve source IDs and selected/omitted relationships, and hold out complete flight tracks. | `tests/adversarial/test_m03_contracts.py::test_adversarial_track_clustering_preserves_source_membership` |
| MP-015 | WHEN the hash-pinned USGS Taos archive is ingested, THE adapter SHALL preserve every valid 19-channel row and its source line number, classify rows only from Line/Tie section headings, and fail closed except for the one source-pinned NUL-truncated record. | tests/data/test_magnetic_taos_qc.py::test_normalizes_all_valid_channels_and_records_the_one_pinned_omission |
| MP-016 | THE Taos source record SHALL remain QC-only while sensor trajectory/lever arm and derivative redistribution rights are unresolved; radar clearance SHALL NOT be called magnetic-sensor height or used to claim inversion eligibility. | tests/data/test_magnetic_taos_qc.py::test_normalizes_all_valid_channels_and_records_the_one_pinned_omission |
