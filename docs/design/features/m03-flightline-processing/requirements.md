# M03 mapped flight-line processing requirements

Status: local component gates pass; full M03 remains unaccepted. The component does not replace the SDD's provider-data acceptance gate.

R-M03-01 THE CSV adapter SHALL require an explicit one-to-one map for projected easting/northing, field value, line ID, flight/tie role, sensor height and unique acquisition order within each line.
Gate: tests/numerics/test_magnetic_processing.py::test_csv_adapter_requires_explicit_columns_and_hashes_original_bytes

R-M03-02 THE request SHALL declare its source digest, citation, rights, processing state, measured quantity, value unit, sensor-height reference, CRS and projected metric coordinate frame.
Gate: tests/numerics/test_magnetic_processing.py::test_value_quantity_and_sensor_height_reference_are_mandatory and tests/numerics/test_magnetic_processing.py::test_geographic_degrees_are_rejected_for_metric_spacing

R-M03-03 WHEN height QC identifies an outlier, THE processor SHALL report it and retain the observation without applying a correction.
Gate: tests/numerics/test_magnetic_processing.py::test_height_outlier_is_reported_and_original_observation_is_retained

R-M03-04 THE holdout partition SHALL keep complete flight lines together and separate fit and held-out line IDs.
Gate: tests/numerics/test_magnetic_processing.py::test_blocked_line_holdout

R-M03-05 THE held-out interpolation SHALL be scored only where the fit-supported triangulation predicts a finite value and SHALL report support coverage separately.
Gate: tests/numerics/test_magnetic_processing.py::test_blocked_line_holdout

R-M03-06 THE gridded result SHALL preserve axes, units and an explicit support mask; unsupported cells SHALL NOT be presented as measured values.
Gate: tests/numerics/test_magnetic_processing.py::test_blocked_line_holdout

R-M03-07 IF duplicate fit coordinates occur, THE processor SHALL reject them rather than silently averaging line observations.
Gate: tests/numerics/test_magnetic_processing.py::test_exact_duplicate_training_coordinate_fails_instead_of_averaging

R-M03-08 THE result SHALL make no correction, provider-grid equivalence, inverse-model or scientific-release claim without the corresponding source data and independent evidence.
Gate: tests/numerics/test_magnetic_processing.py::test_blocked_line_holdout

R-M03-09 THE crossover QC SHALL calculate geometric segment intersections from explicit per-line acquisition order, interpolate both observed values at each intersection, report signed residuals and aggregate metrics, and SHALL NOT apply tie-line leveling.
Gate: tests/numerics/test_magnetic_processing.py::test_crossover_interpolation_reports_independent_tie_offset_without_applying_leveling

R-M03-10 WHEN a caller selects a fully supported rectangular subgrid with uniform metric spacing, THE optional upward-continuation utility SHALL apply the harmonic Fourier transfer to non-affine residuals, preserve an affine regional plane, retain parent-result hash/coordinates/units, report periodic-edge seam diagnostics, and reject unsupported/nonfinite cells rather than filling them.
Gate: tests/numerics/test_magnetic_continuation.py::test_affine_harmonic_field_is_preserved_at_height, tests/numerics/test_magnetic_continuation.py::test_single_harmonic_decays_by_analytic_fourier_transfer, tests/numerics/test_magnetic_continuation.py::test_m03_result_roi_preserves_coordinates_and_rejects_unsupported_cells, tests/numerics/test_magnetic_continuation.py::test_cli_hashes_parent_result_and_never_overwrites

R-M03-11 THE public browser workbench SHALL execute the canonical Python M03 implementation locally in an isolated Web Worker, preserve user survey bytes on-device, expose explicit input mapping and physical assumptions, and enforce documented input/compute bounds with cancellation.
Gate: frontend/src/test/magnetic-local.test.ts and frontend/src/test/magnetic-local-workbench.test.tsx; broader device/resource acceptance remains an open release gate.

R-M03-12 WHEN the browser-local processor reports interpolation values, THE UI SHALL render unsupported cells as unsupported, distinguish line extents from measured paths, show holdout support separately from error, and preserve provenance and limitations in the exported receipt.
Gate: frontend/src/test/magnetic-local-workbench.test.tsx and frontend/src/test/magnetic-survey-geometry.test.ts; visual inspection at desktop and mobile viewport sizes remains a separate release gate. The browser-result schema v2 preserves every original row, measured XY, value, sensor height and declared acquisition order; the geometry view draws paths from these samples, while the interpolation grid remains a separate derived product.

R-M03-13 THE reviewed USGS Amargosa adapter SHALL verify the compressed source digest, gzip expansion, fixed-width record and row-count pins, preserve the three distinct magnetic channels, and transform declared NAD27 coordinates into the declared metric CRS with x/y ordering explicit.
Gate: tests/data/test_sources.py::test_amargosa_source_contract_is_pinned_and_attributed and tests/numerics/test_magnetic_amargosa.py::test_fixed_width_reader_keeps_channel_identity_and_checks_exact_archive

R-M03-14 WHEN local source segments share a cross-track cluster, THE Amargosa adapter SHALL deterministically select one representative segment per physical-track cluster, preserve every source ID and selected/omitted relationship in the receipt, and hold out complete selected flight tracks.
Gate: tests/numerics/test_magnetic_amargosa.py::test_track_clustering_selects_one_longest_segment_per_physical_line and tests/numerics/test_magnetic_processing.py::test_blocked_line_holdout
