# M03 mapped flight-line processing validation

| Requirement | Adversarial check | Gate |
|---|---|---|
| MP-001 | Omit required CSV columns from the map and ensure no column inference is attempted. | `tests/adversarial/test_m03_contracts.py::test_adversarial_csv_mapping_is_not_inferred` |
| MP-002 | Remove the sensor-height reference from otherwise valid source metadata. | `tests/adversarial/test_m03_contracts.py::test_adversarial_incomplete_physical_provenance_is_refused` |
| MP-003 | Inject a single large height outlier and confirm its row and field value remain present. | `tests/adversarial/test_m03_contracts.py::test_adversarial_height_flag_does_not_delete_or_correct_sample` |
| MP-004 | Mix flight and tie observations, then verify entire flight identities stay on one side and tie rows never enter fit. | `tests/adversarial/test_m03_contracts.py::test_adversarial_split_never_leaks_samples_or_ties` |
| MP-005 | Force every holdout prediction unsupported and confirm metrics become null rather than a zero-error score. | `tests/adversarial/test_m03_contracts.py::test_adversarial_unsupported_holdout_is_not_scored_as_zero` |
| MP-006 | Force the fitted hull to support no cells and verify the mask, not encoded zeros, determines support. | `tests/adversarial/test_m03_contracts.py::test_adversarial_grid_keeps_unsupported_cells_masked` |
| MP-007 | Duplicate a fit coordinate under a different line identity and require refusal instead of averaging. | `tests/adversarial/test_m03_contracts.py::test_adversarial_duplicate_fit_coordinates_are_rejected` |
| MP-008 | Inspect a successful authored-data run for prohibited correction, provider-match, inverse and release claims. | `tests/adversarial/test_m03_contracts.py::test_adversarial_processing_result_keeps_acceptance_claims_false` |
| MP-009 | Inject a known tie offset and verify the signed QC residual while source values remain uncorrected. | `tests/adversarial/test_m03_contracts.py::test_adversarial_tie_offset_is_diagnostic_only` |
| MP-010 | Verify v1 continuation compatibility and v2 acceptance; mutate a measured v2 sample and require the canonical parent digest to change. Remove one support cell and verify continuation rejects instead of filling it. | `tests/adversarial/test_m03_contracts.py::test_adversarial_continuation_accepts_v2_and_binds_survey_samples`; `tests/adversarial/test_m03_contracts.py::test_adversarial_continuation_refuses_unsupported_cells` |
| MP-011 | Inspect the browser entry path for local bytes, hard caps, cancellation and absence of an upload fallback. | `tests/adversarial/test_m03_contracts.py::test_adversarial_browser_lane_stays_local_and_bounded` |
| MP-012 | Inspect result views for explicit masking, measured geometry, and source/result export provenance. | `tests/adversarial/test_m03_contracts.py::test_adversarial_view_preserves_mask_and_provenance` |
| MP-013 | Mutate the fixed-width source and its pinned compressed digest independently; require both refusals. | `tests/adversarial/test_m03_contracts.py::test_adversarial_amargosa_archive_pins_bytes_and_fixed_width` |
| MP-014 | Add a short duplicate source segment and verify deterministic representative selection and original row identity. | `tests/adversarial/test_m03_contracts.py::test_adversarial_track_clustering_preserves_source_membership` |
| MP-015 | Mutate the pinned Taos archive and add a second malformed row; require refusal while the reviewed single NUL-truncated source record remains exactly accounted for. | `tests/adversarial/test_frenchman_profiles.py::test_adversarial_changed_taos_archive_hash_is_refused` |
| MP-016 | Alter the Taos use/rights declaration and require the pinned source record to remain provider-link-only and sensor-height-ineligible. | `tests/adversarial/test_frenchman_profiles.py::test_adversarial_taos_source_remains_qc_only` |
| MP-017 | Change the pinned USGS source bytes while keeping the expected file size, then require the importer to refuse before producing normalized rows. | `tests/adversarial/test_frenchman_profiles.py::test_adversarial_changed_provider_bytes_are_refused_before_normalization` |
| MP-018 | Mutate normalized CSV bytes independently of the QC receipt and require the bundle build to stop before creating output. | `tests/adversarial/test_frenchman_profiles.py::test_adversarial_normalized_byte_drift_is_refused_against_qc_manifest` |
| MP-019 | Alter normalized input after its QC manifest was written and verify that no compressed browser bundle is emitted. | `tests/adversarial/test_frenchman_profiles.py::test_adversarial_normalized_byte_drift_is_refused_against_qc_manifest` |
| MP-020 | Perturb one non-sentinel magnetic channel and add a zero total-field sentinel; require the residual to expose the perturbation while excluding the sentinel from closure. | `tests/adversarial/test_frenchman_profiles.py::test_adversarial_closure_exposes_mutated_channel_and_excludes_zero_total_sentinel` |
| MP-021 | Flip one compressed byte, one decoded CSV byte, and the declared size bound in turn; each altered payload must be rejected while both exact server representations pass. | `frontend/src/test/magnetic-frenchman-adversarial.test.ts::adversarial: verifies compressed and transparently decoded bytes against both pinned identities` |
| MP-022 | Insert a duplicate station and a missing channel inside derivative stencils; require all unsupported estimates to remain null. | `frontend/src/test/magnetic-frenchman-adversarial.test.ts::adversarial: refuses derivative support across duplicate stations or missing samples` |
| MP-023 | Inject a single Fourier harmonic with known wavenumber and amplitude; refute a derivative-sign or continuation-factor error by requiring the analytic-signal amplitude and `exp(-abs(k)h)` attenuation to match closed form within the recorded tolerance. | `frontend/src/test/magnetic-profile-methods.test.ts::adversarial: verifies harmonic analytic amplitude and upward-continuation attenuation` |
| MP-024 | Split a profile at a missing source sample and verify no derived value or peak crosses the gap; verify finite-segment edges remain unsupported. | `frontend/src/test/magnetic-profile-methods.test.ts::adversarial: never bridges a missing sample and keeps segment edges unsupported` |
| MP-034 | Generate exact contact and thin-sheet profiles with known absolute plane separation, center, scale and offset; require same-shape separation/center recovery and lower fit residual than the competing shape after unit/amplitude rescaling. Then use a flat window, a missing sample and an edge-truncated window and require unresolved separation without inventing support. Verify the exported field names it an absolute separation, includes spacing/search bounds and explicitly says the source side is unidentifiable. | `frontend/src/test/magnetic-profile-methods.test.ts::adversarial: recovers ideal 2D contact and thin-sheet absolute separations from their distinct analytic-signal shapes`; `frontend/src/test/magnetic-profile-methods.test.ts::adversarial: does not return a separation for flat, edge-truncated, or explicitly missing local windows`; `frontend/e2e/frenchman-method.spec.ts::adversarial: Frenchman measured-profile analytic-signal controls and export` |
| MP-025 | Duplicate adjacent projected stations in acquisition order and require both rows to remain unsupported while valid sides are independently analyzed; decreasing coordinates must fail closed. | `frontend/src/test/magnetic-profile-methods.test.ts::adversarial: excludes both repeated-station rows, splits support, and rejects invalid settings`; Frenchman A browser acceptance |
| MP-026 | On the full 37,256-row Frenchman A traverse, require calculation in a cancellable browser worker and complete a pair of parameter changes within 2 s while computation proceeds; then verify the output CSV and responsive phone view. | `frontend/e2e/frenchman-method.spec.ts::adversarial: Frenchman measured-profile analytic-signal controls and export` |
| MP-027 | Inject a wrong contact count, malformed/nonfinite window, and above-surface root; require explicit residual evidence or rejection, preserve rejection counts, and never convert candidates into geological picks. | `tests/test_magnetic_profile_msw.py::test_adversarial_wrong_source_count_is_reported_by_residual_not_hidden`; `tests/test_magnetic_profile_msw.py::test_adversarial_malformed_windows_are_refused`; `tests/test_magnetic_profile_msw.py::test_adversarial_above_surface_root_is_retained_but_fit_is_not_admitted` |
| MP-028 | Supply an unrelated CSV schema, duplicate/gapped stations, and an existing destination; require schema refusal before solving, preserve unsupported row identity, and leave the prior output bytes unchanged. | `tests/test_magnetic_profile_msw_cli.py::test_adversarial_cli_rejects_wrong_source_schema_before_solving`; `tests/test_magnetic_profile_msw_cli.py::test_adversarial_cli_excludes_both_duplicate_rows_and_reports_short_segments`; `tests/test_magnetic_profile_msw_cli.py::test_adversarial_cli_refuses_existing_output_without_force` |
| MP-029 | Permute candidate row order, perturb one residue above tolerance, alter one shared source setting, and drop a row; require sorted parity for within-tolerance rows and refusal or a failed verdict for each mismatch. | `tests/test_compare_msw_candidate_exports.py::test_adversarial_comparator_sorts_rows_and_enforces_per_field_tolerances`; `tests/test_compare_msw_candidate_exports.py::test_adversarial_comparator_rejects_setting_and_count_mismatch`; `tests/test_compare_msw_candidate_exports.py::test_adversarial_comparator_fails_when_one_coordinate_or_residue_exceeds_tolerance` |
| MP-030 | Change the half-stride start offset and source count; require complete attempted/accepted/rejected accounting, then repeat seeded complex-noise levels and compare the full output byte-for-byte. | `tests/test_msw_sensitivity.py::test_adversarial_scan_matrix_reports_every_window_for_each_declared_offset`; `tests/test_msw_sensitivity.py::test_adversarial_seeded_noise_sensitivity_repeats_exactly`; `tests/test_msw_sensitivity.py::test_adversarial_receipt_writer_refuses_overwrite_and_cleans_temporary_file` |
| MP-031 | Fit exact one-, two-, and three-contact synthetic signals, independently perturb root order/residue components in the comparison, and provide invalid source-count/order inputs; require known roots/residues, explicit error accounting, and fail-closed input validation. | `tests/test_magnetic_profile_msw_direct.py::test_adversarial_independent_physical_pole_fit_recovers_exact_synthetic_contacts`; `tests/test_magnetic_profile_msw_direct.py::test_adversarial_fit_refuses_invalid_source_counts_and_coordinate_order`; `tests/test_magnetic_profile_msw_direct.py::test_adversarial_synthetic_comparison_reports_residue_errors_after_permutation_matching` |
| MP-032 | Select stride 1 on measured traverse A and require an over-limit alert plus a disabled Run control before worker startup; then select a supported stride and complete the browser solver path. | `frontend/e2e/frenchman-method.spec.ts::adversarial: Frenchman multi-source Werner runs locally and reports candidate or negative evidence` |
| MP-033 | Attempt to write inside the repository and to an existing external receipt; require the wrapper to stop before launching the benchmark and leave all pre-existing bytes unchanged. Local-only: Windows PowerShell is required by the operating-system process sampler. | `tests/adversarial/test_m03_browser_resource_admission.py::test_adversarial_wrapper_refuses_repository_output_and_overwrite` |

These are bounded implementation counterexamples and contract checks. They do
not qualify provider processing, field prediction, sensor elevation, method
acceptance or actual-host capacity.

Run on the local pinned pipeline environment (NumPy 2.2.6, SciPy 1.15.2):

```powershell
.venv-pipeline\Scripts\python.exe -m pytest tests\numerics\test_magnetic_processing.py -q
.venv-pipeline\Scripts\python.exe -m ruff check data-pipeline\magnetic_processing.py tests\numerics\test_magnetic_processing.py
```

Observed during implementation: the initial random whole-line holdout selected an exterior line, giving zero convex-hull support. The failing control exposed the defect. The split was changed to select a seeded contiguous interior block along the measured flight-line-normal coordinate. The focused line-processing suite passes 14 tests; the new upward-continuation suite passes 11 tests. Line controls construct crossing flight/tie lines on an analytic plane, recover a deliberately injected 7 nT tie offset from independent segment interpolation, reject duplicate per-line sample-order keys and excessive segment-pair work, and exclude parallel/collinear segment pairs. Continuation controls recover the affine plane, match the analytic Fourier attenuation of a single mode, preserve grid coordinates/units and parent-result digest, reject unsupported/nonuniform grids, and refuse output overwrite. These are authored algorithm controls, not field evidence.

The SDD-declared `tests/numerics/test_magnetic_processing.py::test_blocked_line_holdout` symbol is present. The optional `data-pipeline/magnetic_continuation.py` utility now passes analytic affine-plane preservation and single-Fourier-mode attenuation checks, rejects incomplete support and nonuniform axes, binds outputs to the parent M03 artifact digest, and refuses overwrite. Reproduce with `.venv-pipeline\Scripts\python.exe -m pytest tests\numerics\test_magnetic_processing.py tests\numerics\test_magnetic_continuation.py -q` and Ruff on both implementation and test files. These controls verify the spectral operator only; they are not measured survey evidence.

This structural and numerical evidence does not confer M03 scientific acceptance. M03 remains unaccepted because Charleston provider assets and source-specific processing comparison, tie-line/diurnal/IGRF state, measured-data continuation, integrated project/worker/view flows, and live browser/host gates remain incomplete. Continuation additionally assumes a caller-selected complete uniform ROI and a periodic FFT extension; the returned seam diagnostic is review evidence, not an automatic quality pass.

## Authenticated project intake: 2026-10-27

`POST /api/projects/{project_id}/datasets` now admits an owned `magnetic_csv`
only with an explicit seven-column M03 map, source citation, processing state,
measured quantity, sensor-height reference, declared nT units and projected
metric CRS. Admission scans the CSV header and bounded row count without
retaining its observations in the API process, rechecks the raw SHA-256, and
stores a canonical source-bound dataset receipt. `GET .../methods` rechecks the
owned source, rights attestation and physical metadata and reports the M03
method as `pending_host_admission`; it does not claim that numerical processing
has run. Intake and existing dataset API tests pass.

## Authenticated worker, result and export: 2026-10-27

The worker launches `app.magnetic_compute` with the immutable dataset, original
file, job identity and admitted resource limits. The child re-hashes the source,
uses the same `data-pipeline/magnetic_processing.py` implementation as the local
pipeline, writes a canonical result without overwrite, and adds exact job/source
identity. Parent validation checks the result contract and executing engine
SHA-256 before commit. Result export has its own bounded uncompressed ZIP
contract with units, source citation, rights, attribution and hashes; original
bytes are never included.

`test_admitted_local_m03_worker_creates_provenance_bound_result_and_export`
executes the real API worker and child on an authored planar control, reads the
stored result and round-trips the bundle. Held-out interpolation RMSE is below
`1e-8` nT. Focused API and numerical tests pass, alongside Ruff and diff checks.
The online flag remains off in normal settings until actual ML VPS timing,
memory, scratch and cancellation measurements are reviewed. Authored controls
do not establish field validity: Charleston provider files, source-specific
holdout, browser parity and the M03 scientific acceptance gate remain open.

## Expanded browser/native parity: 2026-10-27

`frontend/src/test/magnetic-local.test.ts` compares the browser Pyodide worker
against the native `magnetic_processing.py` CLI on eight deterministic rotated
surveys. The set varies line spacing and orientation, alternates acquisition
order, perturbs coordinates deterministically, and includes positive and zero
tie-line offsets. It checks the source-byte digest, whole-line split, line and
crossover diagnostics, held-out interpolation, grid coordinates, support mask,
and every supported grid value. The gate keeps contracts, classifications and
support exact, with only floating outputs compared at absolute tolerance
`2e-7` plus relative tolerance `1e-12` to account for the different SciPy/BLAS
builds. The tolerance is explicit so platform variation cannot silently alter
splits, coverage, or result interpretation.

The same test requires both runtimes to reject duplicate per-line sample order
and a survey whose distinct flight-line geometries share an indistinguishable
center direction. The complete browser file passes six tests; the M03
processing/continuation suites pass 25 tests and Ruff passes. These are
controlled synthetic parity and rejection checks. They do not demonstrate
Charleston field-data parity or open hosted job admission.

## 2026-11-21: bounded crossover sweep and BAS SPARC measured-line case

The crossover implementation now sweeps segments sorted by their minimum
easting. It expires segments whose x extent has passed, checks y-envelope
overlap for opposite roles, and then calls the same exact segment predicate.
The two-million limit remains; its unit is now the actual envelope-overlapping
candidate pair rather than every possible cross-role Cartesian pair. Focused
controls compare crossings and residuals, verify disjoint-pair pruning, and
exercise the candidate limit. The full data-scale check below completed without
raising that budget.

The BAS SPARC PDC object was imported from the exact local bytes through the
source ledger and reverified at 69,305,816 bytes and SHA-256
`db63cf49dada843676429376f1991f2531c37eab8007f1da2feeb22b3b7943f8`. The
source-specific parser retained all 209,370 numeric rows in an external
inventory and produced M03 tables without modifying the input. Geometry-only
axis classification found 69 profiles and 18 ties, cross-checked against the
provider's `Line`, `Tie`, `Random` and `Special` markers. MagML had zero tie
samples, matching the provider record.

On MagL, M03 computed 648 crossings from 1,236 envelope-overlapping pairs; the
interpolated crossover residuals were mean signed -0.824 nT, MAE 3.311 nT and
RMSE 36.780 nT. At those intersections, the absolute sensor-height difference
had median 36.63 m, p90 787.73 m and maximum 1,464.10 m. The absolute field
difference had median 0.00716 nT, p95 1.516 nT and maximum 784.798 nT. The
field mismatch therefore remains a descriptive geometric QC statistic: M03
does not correct for height or infer a magnetic gradient, and the residual
cannot be labelled a leveling error. The result view plots the paired quantities,
shows its 98% central zoom and preserves exact values in point tooltips.

A paired MagL/MagML blocked-line experiment used identical 66
profiles and 14 held-out lines. Both runs scored 32,895 observations with
32,872 supported (99.930%); RMSE was 223.900 nT for MagL and 223.979 nT for
MagML. This is a single-survey spatial interpolation result, not a
microlevelling evaluation or independent accuracy estimate. The provider's
reported below-1-nT mean crossover error is after microlevelling and cannot be
recomputed from MagML because tie values are absent. No magnetic inversion,
geological truth, provider-grid reproduction or scientific acceptance is
claimed. See the [source-specific dossier](../../../research/sparc-northern-palmer-magnetic.md)
and the [BAS source record](https://data.bas.ac.uk/full-record.php?id=GB/NERC/BAS/PDC/01358).

The run records, normalized tables and result JSON files remain under the
configured external data root; none of the 69 MB source or 100 MB row inventory
was added to Git. Exact input, code and result hashes are recorded in the
external `case-receipt-v001.json` beside those JSON files. Source-specific field processing is still not sufficient for
full M03 acceptance: provider-grid comparison, independent error evidence,
measured-data continuation and integrated browser/project views remain open.

## Warm-worker and resource profile: 2026-10-27

Successful browser-local jobs now reuse a serialized Pyodide/SciPy worker for
five minutes of idle time. The worker reports initialization versus warm reuse,
processing and total worker time, plus Pyodide WASM heap capacity. Per-run
Python objects are function-scoped and the serialized result string is deleted
after transfer. Cancellation and timeout terminate the worker; a browser test
aborts at the processing stage and verifies the next request loads a fresh
runtime and produces the correct source-bound output.

Reproduce the controlled 25,000-row benchmark from the repository root with:

```powershell
$profile = Join-Path $env:GEOPHYSICS_LOCAL_DATA_ROOT 'validation\m03-browser-profile-current.json'
pwsh -NoProfile -File tools\m03\benchmark_browser_process_tree.ps1 `
  -Output $profile -Repeats 3 -SampleIntervalMs 500
```

The benchmark refuses paths inside the repository and refuses overwrite. Its
input is an authored deterministic 1,040,828-byte parallel-line CSV, not field
data. On this measured host (headless Chromium 153.0.8010.12, 1280 x 900,
32 reported hardware threads and 32 GiB reported device memory), the cold run
took 8.83 s wall time (3.58 s runtime/package initialization; 5.16 s processing).
Three warm runs took 2.01–2.12 s wall time, with a 2.09 s median. All four
reported Pyodide WASM linear heaps had 187,695,104 bytes capacity (about
179 MiB). The exact receipt is
[`m03-browser-resource-profile-2026-10-27.json`](../../../validation/m03-browser-resource-profile-2026-10-27.json),
SHA-256 `3ca36efeb1acfdcca3c4a5f7e52f4ef4640f59c385a657d8bea4ec07e13ff260`.

The JS heap sample is main-thread `performance.memory`; it does not include
worker RSS, and WASM capacity is the allocator's high-water capacity, not
total browser memory. This one local headless host is not a supported-device
population. Cross-device process-memory/latency qualification, Charleston
provider files and field holdout, and actual ML VPS admission remain open.

## Current-source repeat: 2026-11-06

The same authored 25,000-row control was rerun against the current worker and
Python processor. The receipt pins both current source hashes and is preserved
at [`m03-browser-resource-profile-2026-11-06.json`](../../../validation/m03-browser-resource-profile-2026-11-06.json),
SHA-256 `cf2eca3739589d39e8c199c97a8b258da3f13b379b25e8404458d5170e19f0a0`.
Headless Chromium 153.0.8010.12 reported 32 logical threads and 32 GiB device
memory at a 1280 × 900 viewport. Cold wall time was 9.81 s. Warm runs were 1.55,
1.80 and 3.89 s; all four runs reported a 187,695,104-byte WASM heap capacity.
The third warm run was slower, so the full range is retained rather than hidden
by a best-case summary.

This is a fresh same-host repeat, not a new device class. Main-thread heap
sampling still excludes worker RSS, browser-process memory is not measured,
and emulated phone viewports do not establish physical mobile-device
performance. The outstanding cross-device resource gate, provider-source
validation and VPS admission remain open.

## Current-source process-tree profile: 2026-12-13

`tools/m03/benchmark_browser_process_tree.ps1` now wraps the exact 25,000-row
browser benchmark and samples the benchmark Node process plus its live Windows
descendants every 500 ms. It rejects repository-local output and refuses to
overwrite an existing receipt. The wrapper's path refusal was executed and
verified; the run used the same authored deterministic 1,040,828-byte CSV
(SHA-256 `6351c120544b6b60cc62a33ae449572e3f8bb45a2f3a5c8d3fc52fc23b9b9364`),
Chromium 153.0.8010.12, 32 reported logical threads, 32 GiB reported device
memory, and 1280 × 900 viewport. Current worker and Python source hashes are
`2726ea060c32586ab02b7c8e88565f629ac0beffac12ca6b3959f9e4d679fa44` and
`80d8874be3ce8bbb9e67ba01bcb49764bea154fc63f78c1cafee6253315bb2e3`.

The cold run took 6.97 s (3.44 s runtime initialization and 3.42 s processing);
warm wall times were 1.734, 1.738 and 1.768 s. All runs reported 187,695,104
bytes of Pyodide WASM linear-heap capacity. The main-thread JavaScript heap
sample was 20.5 MB. The 55 process-tree samples observed a peak aggregate
working set of 1,592,205,312 bytes (about 1.48 GiB). The receipt is stored
outside Git at
`validation/m03-browser-profile-2026-12-13-process-tree-v3.json` under the
configured external data root, SHA-256
`4faca03da86ed9a566a80e7ea0b275fa353e90952f8c222450030acc806da9b1`.

This Windows working-set sum includes shared pages, can miss peaks between
samples, and is neither private commit nor incremental application memory.
It is one headless desktop and one authored survey, not physical-phone,
low-memory-device, field-survey or ML-VPS qualification. M03's cross-device
and actual-host resource gates remain open. Same-day cold wall-time
measurements ranged from 6.97 s to 148.86 s; the slower run spent 141.87 s
initializing the network-fetched Python runtime and packages, so the cold
network/package path needs device and connection characterization.

## 2026-12-06: measured Amargosa browser/native parity and responsive map

The public USGS Amargosa gzip was reverified against its pinned source digest
and processed with the reviewed fixed-width parser and track selector. Its
1,194 selected measured rows were passed through the browser-local CSV lane.
The exported browser result and native `magnetic_processing.py` result matched
structurally and across all 10,011 numeric comparisons, with maximum absolute
difference zero. The retained seed, exact source and CSV hashes, software
versions, held-out lines and metrics are in the
[measured-data browser validation receipt](../../../validation/m03-amargosa-browser-local-2026-12-06.md).

Rendered inspection used the production build at desktop and phone viewport
sizes. The measured-coordinate aspect ratio now determines the map view height,
preserving equal metric scale while filling the available map width. SVG labels
scale to remain legible on a phone, and only the selected line is labelled at
narrow widths to avoid track-label collisions. A Spanish phone session selected
tie line T001, advanced one sample to 64.1 m cumulative distance, respected
reduced motion and exported the result. The receipt includes screenshots and
browser/network observations. This is local desktop/phone viewport evidence,
not physical-device qualification or Felipe's visual acceptance.

The case remains descriptive interpolation, not inversion or truth recovery.
Provider-grid comparison, corrections/lineage validation beyond the reviewed
source report, independent-site validation, field continuation, host admission
and full M03/product acceptance remain open.
## USGS Taos archive ingestion: 2026-12-12

The pinned external source at D:/_Datos/CAOS_Geophysics/data/downloads/usgs-taos-2004-1229/tlines.asc was rehashed and parsed in full. Source size/SHA-256: 72,681,237 bytes / c13176cd7c0f8af4af9300c3e0597d5db19b45b6731db422fdb1be1cdbdfe154. The parser retained 338,854 observations across 138 flight-line and 9 tie-line sections (301,905 flight; 36,949 tie), without thinning. Every normalized record points to an increasing physical source-line number. One record at source line 261030 (line ID 30070) contains 163,840 NUL bytes and is rejected as malformed; it is counted in the output manifest and remains untouched in the original source file.

The ignored external normalized CSV is 57,458,634 bytes, SHA-256 62c78f7aee0706dc38af83a77f3406398c47040bb7d900ba7c6497d8748a8677. A separate CSV reread confirmed manifest row counts, role counts and the normalized-file hash. The local acquisition receipt reports existing-verified. The exact archive and derived CSV remain outside Git because the reviewed source rights do not establish derivative redistribution permission.

This proves the parser and source channel inventory on the provider archive. It does not validate field corrections, interpolation, continuation, subsurface recovery or susceptibility inversion. The source remains M03/QC research only and is explicitly ineligible for M04 until actual magnetometer trajectory/lever-arm evidence is obtained. The targeted parser/source-ledger tests pass; this record does not close broader M03 or product acceptance.
## USGS Frenchman Flat archive ingestion: 2026-12-12

The provider file was downloaded from the official USGS OFR 2014-1187 directory to external local storage. Its size is 161,769,397 bytes and SHA-256 is 637379fb0dbcdc51a2e93de0d4d6b3684c148069d9d2f00834f9a092961f25e6. The strict importer wrote all 622,185 source observations to an external normalized CSV of 118,396,443 bytes, SHA-256 2a2472ec7289d51b310f99a7b1009a7f018219e356d3c03d0b8b9696a693e436. An independent reread confirmed row count, profile/date distributions, increasing physical source-line indices and normalized-file hash.

The archive contains 29 named profiles: 23 main lines A-W and six short connectors AA, DD, FF, GG, OO and RR. It has 13 date-section headers and five row-level acquisition dates. Source DATE disagrees with the surrounding date-section header on 177,420 rows; both are retained and this count is exposed. The importer retains 24 asterisk Diurnal_nT and 21 asterisk Mag_nT missing markers plus two zero absolute-field rows, tagging them in appended QC columns and excluding them only from valid-value range summaries. The vertical check between published sensor and ground elevations agrees with SensorHt_m to within -1.65 and +1.53 mm using the US survey foot conversion.

The report's local field parameters are retained as metadata: intensity 49,638 nT, declination 12.7 degrees east, inclination 61.9 degrees down. The data are irregular ground traverses, not a 3D gridded survey. The report documents normal/reversed units, high noise, shallow ambiguous source-location solutions, and inability of sparse traverses to establish strike or continuity. Accordingly this archive is not accepted as an induced-only M04 susceptibility-validation case; no per-reading magnetic uncertainty is supplied. The importer does not remove diurnal values, correct, level, interpolate, filter or invert.

Focused source-ledger/parser tests and Ruff pass. The full provider archive was parsed successfully and its normalized artifact was audited. This is source/data-pipeline acceptance only; it does not implement the published Horizontal Gradient, Multiple-Source Werner, or Analytic Signal workflows, establish independent field-method accuracy, or satisfy full M03/M04/product acceptance.

## Frenchman Flat full-profile bundle and browser diagnostics: 2026-12-12

The deterministic profile builder consumed the source-bound 118,396,443-byte normalized table (SHA-256 `2a2472ec7289d51b310f99a7b1009a7f018219e356d3c03d0b8b9696a693e436`) and produced 29 compressed per-profile CSV files, totalling 22,552,956 bytes. The generated browser preview contains 6,340 coordinate points selected in original acquisition order. It is a map-only display reduction; all selected profile files contain every provider row and all 24 normalized fields. Profile C is the largest compressed file at 2,510,828 bytes. Static copy has a 24,000,000-byte aggregate profile bound, 3,000,000-byte per-profile bound, and source-bound SHA pins for the manifest and overview.

An independent validator reread and matched all 622,185 normalized rows against their per-profile compressed rows, including every field and source line number. It verified all 29 line counts and the exact compressed profile digests. It independently recomputed the channel closure on 622,161 valid rows: signed mean `3.9700334782115505e-05 nT`, MAE `0.0022715342188037034 nT`, maximum absolute residual `0.010000000006986198 nT`, and 555,886 rows within the 0.01 nT decimal-serialization comparison threshold. This threshold is not an uncertainty estimate. The remaining 6,275 valid rows outside that threshold remain visible in aggregate counts; no channel is modified.

The app now exposes an English/Spanish Frenchman Flat field case. It plots the measured traverse network in UTM coordinates, distinguishes the 23 report traverses from six connectors, and labels the map preview decimation. Selecting a source profile loads all its original normalized observations after a SHA-256 check. The selected channel, full-resolution line curve, exact row readout, cumulative projected path distance, and downloadable full normalized profile are interactive. The browser also computes `Mag_nT - BaseMag_nT - Diurnal_nT` and a three-point, nonuniform Lagrange derivative. For the derivative, the analytic quadratic control recovers the exact derivative on uneven spacing; a duplicate station or a missing channel in the three-point stencil yields no value. The derivative is explicitly labelled a one-dimensional line-direction diagnostic and is not identified with the report's two-dimensional HG, PDEPTH, analytic signal, or MSW implementation.

Focused Python tests for the builder, source parser and ledger passed (66 tests); Ruff passed. The full-source row comparison passed. These checks establish exact profile access and the implemented descriptive diagnostics only. The field-method implementation and parity against USGS PDEPTH solutions, independent geological validation, and complete M03/M04/product acceptance remain open.

## Frenchman browser and payload integrity acceptance: 2026-12-12

The browser loader verifies a profile's exact compressed identity and decoded identity. It accepts either the gzip bytes or the exact decoded CSV that a static server may return after transparent `Content-Encoding` processing. It enforces the declared decompressed-byte ceiling before parsing. Adversarial Vitest controls pass for both representations and reject a flipped compressed byte, changed decoded byte, and payload above the size ceiling. The derivative tests also refuse stencils containing duplicate projected stations or missing channel values.

Local Playwright acceptance used the built static app at `http://127.0.0.1:4174/`; it is not a hosted-release check. At 1440 × 1000, profile C loaded all 67,434 observations, preserved the exact selected source-line readout, and downloaded a 67,434-row full-resolution CSV of 12,803,593 bytes. Its 2,510,828-byte gzip response expanded to that exact byte count; browser Resource Timing recorded 127.2 ms for this local run. The 390 × 844 Spanish dark-mode viewport had no horizontal overflow, honored reduced motion, and recorded zero QA failures. The transfer timing is a single local observation, not a service-level latency claim. The machine-readable report and screenshots were retained outside the repository under the device data root.

The current focused test run passes 16 Python tests across the Frenchman importer/profile bundle and Taos QC suites, Ruff on those Python files, and six tests across the two Frenchman Vitest files. The current TypeScript production build also passes. These gates accept the bounded browser profile workflow and payload integrity only. They do not implement or validate the report's Horizontal Gradient, Multiple-Source Werner, Analytic Signal or PDEPTH algorithms; do not establish a field inversion or geological recovery; and do not close M03, M04, the repository-wide SDD or product acceptance. Actual ML VPS release validation remains separate and open.

## Frenchman 1D analytic-signal profile method: 2026-12-13

The browser now has an explicit user-triggered 1D profile analytic-signal calculation for the 23 report traverses. It uses the source `Diurnal_nT` channel, per-segment mean-spacing linear resampling, linear detrend/restoration, 5% cosine taper, zero-padded FFT, Fourier upward continuation, and spectral horizontal/vertical derivatives. It runs in a cancellable worker. The user can change controls while the worker runs; the output and CSV retain the height/window captured at calculation start. The browser exposes local maxima and three-point amplitude curvature without interpreting those features as a depth or a confirmed contact.

The real traverse A input contains 37,256 source rows and no missing `Diurnal_nT` values. Its acquisition-order path contains 10 rows at duplicate projected positions. The method excludes all 10 duplicate-position rows, splits support, and leaves 5,496 of 37,256 output rows blank across duplicates and unsupported finite-profile edge neighborhoods. At 195 ft (59.436 m) continuation and a 33-point local window, the CSV contains 31,760 fully supported rows; supported amplitude ranges from 0.006669120994 to 0.396409619754 nT/m and 25 local maxima are reported. The full 2,645,896-byte CSV has SHA-256 `58f42dbd161b124fefba5a48954dbe0955f82e6cb8917d1c654b78719ce89c24`. Its header binds the Frenchman source SHA-256 `637379fb0dbcdc51a2e93de0d4d6b3684c148069d9d2f00834f9a092961f25e6`, compressed profile SHA-256 `b0df6836f6a204416c2198829d538c947212a10089ce6248787b0cf2679ac440`, and decoded profile SHA-256 `0d0dbbd92fef940cf012da45e6fd0c42c0edb3a610cd03ba096635b7eb68b3da`.

Numerical controls pass four targeted Vitest cases: closed-form harmonic amplitude and continuation attenuation, irregular-spacing resampling with source immutability, missing-row splitting and edge masking, and duplicate-station exclusion plus decreasing-coordinate refusal. The production TypeScript gate passed. The 1D analytic-signal worker bundle passed a production Vite build after the complete static data tree was restored and verified (148 declared files; 130 Frenchman/product files; zero declared absences). Playwright passed the built local application: the two parameter changes while a run was active completed under the declared 2-second bound; the result remained labelled with 195 ft/33 samples; CSV provenance/settings checks passed; the browser reported no page errors; and the 390 px phone viewport had no horizontal overflow. Navigation-to-visible-results instrumentation was 18.0 s and includes page/data loading, worker startup and rendering; it is not a solver-only timing. Desktop and phone screenshots plus the CSV are retained outside the repository under `D:\_Temp\CAOS_Geophysics\frenchman-method-qa-2026-12-13`.

This accepts the disclosed profile diagnostic and its browser workflow only. It is not a reproduction of USGS PDEPTH outputs, an implementation of the report's HG/MSW depth workflows, a field-validated depth estimator, or proof of geological recovery. The Frenchman source still does not qualify the induced-only M04 inversion. Full M03/M04/product gates and deployed-release verification remain open.

## Frenchman 2D multiple-source Werner contact scan: 2026-12-13

The implementation adds the Hansen–Simmonds complex least-squares/polynomial-root contact formulation in `data-pipeline/magnetic_profile_msw.py` and runs that exact Python source in a browser Web Worker through Pyodide 0.29.5 and NumPy. Positive-up Fourier vertical derivatives are negated when constructing the positive-down analytic-signal convention. The scan uses contiguous supported portions of the selected measured traverse, 22 observations per window, and a user-selected stride that also controls window advance. It bounds browser input to 50,000 supported samples and 10,000 windows, preserves all returned roots without clustering, and exposes explicit user cancellation. The CDN-hosted runtime is a client-side dependency: first-run load time depends on network speed; profile samples remain in the browser and are not sent to the VPS.

The actual Frenchman Traverse A browser run used the `Diurnal_nT` channel after the default 200 ft (60.96 m) continuation result, selected three contacts per window and stride 16. It attempted 1,964 windows: 1,284 passed the current rank/condition/equation-residual/root checks and 680 were rejected as above-surface roots. The accepted windows returned 3,852 positive-down candidate roots. The maximum accepted equation residual was 0.01338195 and maximum accepted design condition number was 34,076,920. The numerous shallow, unclustered candidates and conditioning make them unsuitable as geological picks. The program does not implement the report's sheet-source workflow, PDEPTH's selectable window-length/skip behavior (its documented settings still select 22 observations per running window), clustering at a depth-percent radius with a configurable minimum cluster population, or PDEPTH parity. The Frenchman report's selected result uses a 15% radius and a five-solution minimum; the general PDEPTH manual's example uses a minimum of three. No depths or contacts are accepted as geology.

The first Playwright execution completed the measured-profile scan and exposed the result, but its assertion was ambiguous because the method container also contained an SVG `<output role="status">`; the locator was corrected to target the status paragraph. A subsequent attempt reached the browser's 240-second wait limit while the worker was still in its solve stage, so the cold-start wait was raised to 540 seconds and the UI now identifies the active local runtime stage. A cold focused run passed 1/1 in 4.7 minutes overall (240.335 seconds from navigation through rendered results). A further run of the final UI/build passed 1/1 in 1.2 minutes overall, with 19.862 seconds recorded from navigation through visible result, plots, screenshots and cancellation. The browser verified all 3,852 exported root rows and their source/configuration headers, the distance-versus-positive-down-depth plot, the 1,964/1,284/680 attempted/accepted/rejected counts, the above-surface rejection reason, desktop rendering, zero horizontal overflow at 390 px, the corrected 337-row sampled span, user cancellation, and no browser page errors. The updated screenshots, measured-result receipt and exact CSV are retained outside the repository at `D:\_Temp\CAOS_Geophysics\frenchman-msw-browser-2026-12-13`; the machine-readable summary and artifact hashes are `docs/validation/frenchman-msw-browser-2026-12-13.json`. The production build passed after restoring/verifying 148 declared data files, with zero declared absences. The Python MSW tests pass for exact one/two/three-source synthetic recovery, coordinate translation/scaling, wrong source-count residual detection, above-surface rejection, overlapping-window accounting, malformed windows and malformed scanner parameter types.

This evidence validates an independent numerical implementation and its actual-data browser execution only. It does not establish source-depth accuracy, geological recovery, PDEPTH parity, sheet equivalence, or M03/M04/product acceptance. Independent method review, parameter sensitivity, noise/edge experiments, broader measured-line coverage, browser cold-start/resource characterization, and all unrelated product/release gates remain open.

### Same-source browser/native parity follow-up

The final browser E2E run regenerated the 200 ft analytic-signal export and all 3,852 sorted MSW candidate rows. A bounded local CLI then consumed that exact exported CSV, verified the Frenchman source digests and schema, and ran the same Python solver in native NumPy. Both executions used 3 sources, 22 samples per window, stride/window advance 16, 1,964 windows, and returned 3,852 roots. The measured input export SHA-256 is `4ad807dabcccf5a12a02eb790c793d46af3437d67b02a6ec1f7efd5982f31181`; browser candidate SHA-256 is `2b7997727277e7fb137cb039b950a36486847f659c6740377f1384761df44e1c`; native candidate SHA-256 is `056af41da8af52e21bc0d0060442e48c016b170c2c0e1b73698f9f1be62657c8`.

The sorted cross-runtime comparison passed the declared absolute tolerances of 1e-5 m for distance/depth and 1e-6 for each residue component. Maximum absolute differences were 2.89e-7 m, 1.67e-7 m, 2.79e-8, and 2.39e-8, respectively. The native scan's maximum accepted analytic-signal forward reconstruction residual was 9.71e-5; maximum design condition number was 34,076,921. The final browser E2E measured 7.291 s from solve click to completion on a warm local run. These are reproducibility/numerical diagnostics for the same formulation and same source, not an independent algorithm benchmark or geological accuracy evidence. The updated exact run receipt, hashes and parity figures are recorded in [`frenchman-msw-browser-2026-12-13.json`](../../../validation/frenchman-msw-browser-2026-12-13.json). Focused Python tests pass 17 cases, Ruff passes the solver/CLI/comparer scope, and the current production build and focused Playwright run pass. The sensitivity study below is complete for the declared parameter/noise matrix; independent implementation comparison, cross-device memory characterization and field interpretation remain open.

### Deterministic MSW sensitivity experiment: 2026-12-13

`tools/m03/msw_sensitivity.py` ran against the exact 200 ft analytic-signal export above (input SHA-256 `4ad807dabcccf5a12a02eb790c793d46af3437d67b02a6ec1f7efd5982f31181`). The external full JSON receipt is pinned in [`frenchman-msw-sensitivity-2026-12-13.json`](../../../validation/frenchman-msw-sensitivity-2026-12-13.json), SHA-256 `cadd23dbdcfffb148267b6f0383cf649b73848e627289d5428bce7142e9d7b53`. The experiment records all 9 combinations of source count 1–3 and strides 4/8/16, both stride-16 start offsets 0 and 8, and a seeded complex-noise study on 64 deterministically spaced stride-16 windows.

| Controlled variation | Measured result | Interpretation |
|---|---|---|
| Source count 1, stride 16 | 1,459/1,964 windows accepted; 1,459 roots; median depth 81.29 m | One-source candidate distribution differs from the three-source fit. |
| Source count 2, stride 16 | 1,680/1,964 accepted; 3,360 roots; median depth 59.57 m | Count selection materially changes accepted windows and roots. |
| Source count 3, stride 16 | 1,284/1,964 accepted; 3,852 roots; median depth 55.80 m | The selected source count produces many overlapping, unclustered candidates. |
| Source count 3, stride 4 vs 16 | Acceptance falls from 66.5% to 65.4%; median depth changes 55.96 m to 55.80 m; max condition reaches 6.37e9 at stride 4 | Aggregate depth quantiles are similar here, but dense sampling is much more ill-conditioned and creates more highly overlapping windows. |
| Start offset 0 vs 8 rows, source count 3/stride 16 | 1,284 vs 1,286 accepted; median depth 55.80 vs 55.79 m | Aggregate counts/median are similar for this half-stride offset; this does not prove individual contact stability. |
| Seeded noise 0% vs 5%, 64 paired windows | Accepted fraction falls from 46/64 (71.9%) to 14/64 (21.9%); 5% adds 16 large-equation-residual and 34 above-surface rejections | The method's usable-window yield is strongly noise-sensitive. Among accepted matched roots only, normalized displacement remains broad; it is not a depth-error estimate. |

The clean/noise study also records 0.5%, 1% and 2% complex-RMS noise, matched-root displacement normalized by each window's half-span, and per-level residual/rejection counts. Root location and source count have no truth labels for the real profile, so none of these experiments validates field accuracy. They show that a small forward residual is insufficient to justify interpreting roots: the selected source count, window sampling, noise and acceptance filters change candidate populations materially. Focused test coverage is 20 passing tests across solver, CLI, comparator and sensitivity harness; Ruff passes those files.

The method-specific literature and tradeoff record is [`msw-method-research.md`](msw-method-research.md). It distinguishes the Frenchman report's specific five-solution minimum from the general PDEPTH manual's configurable example of three; the current app performs no clustering. The sensitivity harness passes its automated checks. The synthetic nonlinear physical-pole comparison is recorded below; broad device-memory qualification and all field-accuracy claims remain open.

### Independent physical-pole solver comparison: 2026-12-13

An offline alternative was implemented using bounded nonlinear optimization of physical contact coordinates, while solving the complex residues conditionally by variable projection. Unlike the canonical coefficient-polynomial solver, it does not infer pole locations by taking roots of the denominator polynomial. It uses 12 deterministic random starts per fit and records each start's convergence status, function evaluations, cost and optimality. SciPy is isolated in `data-pipeline/requirements-m03-validation.txt`; the web application does not depend on it.

The experiment covers one, two and three ideal contacts on 41 evenly spaced observations over −1,000 to 1,000 m: one exact run and five independent 2% complex-RMS noise realizations for each source count (18 runs and 216 direct-solver starts). Both solvers recover all exact noiseless synthetic roots to numerical precision. All five noisy runs per source count were accepted by the polynomial-root solver and converged in the direct solver. For three contacts, median of each realization's maximum absolute coordinate error was 66.57 m for polynomial-root MSW and 31.32 m for the direct fit; maximum depth errors were 119.77 m and 34.56 m respectively. For one and two contacts, the corresponding median maximum coordinate errors were 1.16 vs 0.60 m and 2.31 vs 1.93 m. The direct fit also produced lower median forward residuals in this synthetic matrix, but this small inverse-crime-limited benchmark does not establish method superiority. Noisy three-contact errors remain large compared with the synthetic depths despite small forward residuals, demonstrating nonuniqueness/sensitivity in the chosen sample geometry.

Across the same 2%-noise controls, the maximum component-wise complex-residue error had median/max values 0.023/0.031 (one contact), 0.041/0.083 (two contacts), and 0.687/0.876 (three contacts) for polynomial-root MSW; the direct fit values were 0.011/0.015, 0.015/0.036, and 0.275/0.335. These parameter errors reinforce that small field residuals do not imply reliable multi-source parameter recovery.

The comparison receipt, including truth coordinates, pole/residue errors, all optimizer starts, Python 3.12.10, NumPy 2.2.6, SciPy 1.15.2, platform and exact source hashes, is [`frenchman-msw-direct-comparison-2026-12-13.json`](../../../validation/frenchman-msw-direct-comparison-2026-12-13.json), SHA-256 `a5fca01b6fd3c33a4de521afd6f7eab7fc5e3dba749b9a8549377ce7617760ba`. The updated runner was executed twice and the parsed results agree. The tests verify exact location/depth/residue recovery for one/two/three sources, malformed input refusal, permutation-safe residue error reporting and full optimizer-start retention. This closes the declared second-implementation synthetic comparison and M03 sensitivity-matrix task; it does not establish Frenchman Flat field accuracy, validate real contact depths, or change the case's QC-only interpretation. The focused solver/CLI/sensitivity/direct-fit suite currently passes 26 tests, and Ruff passes the touched numerical tools.

## Frenchman analytic-signal ideal-shape fits: 2026-12-15

The local 2D source-shape fit is source-identified as an **absolute vertical separation** from the continued observation plane. Because the amplitude equations contain `h^2`, they do not determine the side of the observation plane or a signed depth. The downloadable CSV contract is v3 and includes the mean analyzed spacing, per-segment search-interval formula, explicit source-side ambiguity, fit-quality values, and separate center/separation boundary flags. The bilingual screen also counts resolved versus separation-bound fits.

A focused local Playwright run on the measured USGS Frenchman Flat traverse A completed the analytic-signal calculation and visible diagnostics in 3.7 s; the two control changes together met the existing <2 s interaction gate. Desktop and phone layouts had zero browser exceptions and zero phone horizontal overflow. The run emitted 37,256 rows and 25 local peaks at 59.436 m continuation and a 33-sample window. Both source-shape fits reached their lower separation bound for all 25 peaks; **0/25 separations were resolved**. Median normalized RMSE was 3.70e-6 (contact) and 4.63e-6 (sheet), with R-squared ranges 0.9629–0.9996 and 0.9619–0.9992. Those high local scores do not identify separation: the active bound wins, so the correct measured result is unresolved.

The source-bound CSV receipt, including archive/profile hashes, exported-array hash, settings, fit counts and explicit limits, is [`frenchman-analytic-shape-fit-2026-12-15.json`](../../../validation/frenchman-analytic-shape-fit-2026-12-15.json). Focused Vitest passes 6/6; direct Vite bundling, changed-file TS/TSX transpilation and `git diff --check` pass. The repo-wide `tsc --noEmit` remained too slow to finish in the scoped check and is explicitly not counted as passed. No physical-device memory measurement, noise/multiple-source study, geology validation or whole-product/release acceptance is claimed.
