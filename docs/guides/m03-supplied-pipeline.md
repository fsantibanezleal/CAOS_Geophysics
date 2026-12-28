# Run a supplied M03 survey locally

The native workflow verifies the supplied CSV against a declared SHA-256,
checks the processing state and height declarations, runs the canonical M03
geometry, whole-flight-line holdout and masked interpolation, and writes a
new JSON receipt. Optional reference correction and tie leveling retain
their intermediate evidence. No file is uploaded. Use an external output
directory on E: and keep the original CSV unchanged.

## Reproducible authored control

From the product root, using the pinned pipeline environment
([configuration](../../tests/fixtures/m03-supplied/config.json) and
[CSV](../../tests/fixtures/m03-supplied/survey.csv)):

```powershell
$env:TEMP='E:\_Temp'
$env:TMP='E:\_Temp'
$env:TMPDIR='E:\_Temp'
python -B data-pipeline/magnetic_supplied_pipeline.py --csv tests/fixtures/m03-supplied/survey.csv --config tests/fixtures/m03-supplied/config.json --output E:/_Temp/m03-supplied-control.json
```

The output must not already exist.
The control is synthetic. Its flight offsets and held-out tie residuals can
be checked analytically. Use a new output filename for each run.

## Supply a survey

Copy the example config and set the source ID, exact lowercase CSV SHA-256,
citation, rights decision, evidence for the processing state and height,
projected metre CRS, and physical height kind. Compute the hash with
`Get-FileHash -Algorithm SHA256 <path>` and convert it to lowercase.
The CRS is checked for projected metre axes. The program cannot establish
that the supplied coordinates actually use that CRS.

Use one of these modes:

* `levelled_anomaly` maps seven distinct CSV columns to `easting`,
  `northing`, `value`, `line_id`, `line_role`, `sensor_height_m` and
  `sample_order`. Values must be total-field anomaly in nT. Roles are
  `flight` or `tie`. Set both correction and leveling to null. Provider
  corrections are not repeated.
* `prelevel_anomaly` uses the same mapping. Set leveling to null for QC
  and interpolation only, or provide the explicit leveling declaration
  shown in the control config. A common sensor elevation datum and fixed,
  reliable ties must be independently justified. Declare the held-out tie IDs,
  maximum crossing height difference and maximum line-segment length in
  metres. Every flight needs training-tie support for a leveled result.
* `aligned_raw_total` requires the exact columns in
  `magnetic_reference_correction.COLUMNS`. Set mapping to null and provide
  `reference_correction` with `citation`, `independent_channel_errors`
  and `aligned_channels`. Both flags must be true. The workflow subtracts
  the base departure and supplied main field, propagating independent channel
  standard deviations. This mode does not align channels, estimate lag or
  evaluate IGRF. Use the separate reference tools first if needed and preserve
  their lineage. Leveling is optional only with justified common-datum heights.

For `height_kind`, use `common_datum_elevation`, `terrain_clearance` or
`other_declared`. Terrain clearance can support descriptive interpolation
but cannot qualify a physical crossover leveling fit. The leveling config
requires explicit `common_vertical_datum` and `fixed_reference_ties`
declarations and supporting `reference_evidence`.

An optional `upstream` list records earlier SHA-256, citation and
transformation declarations for derived inputs. The pipeline verifies the
supplied CSV bytes, and does not independently verify those upstream
declarations or rights. The result binds the canonical config and derived
row hashes, retains source-order samples and reports unsupported cells with
a mask. Keep the receipt private when its source rights require it.

## Bounds and interpretation

Inputs are limited to 16 MiB, 5,000 rows, 50,000 grid cells and 300,000
potential flight/tie segment pairs. The underlying M03 processor also
enforces its crossover limit. The output is limited to 64 MiB and cannot
overwrite an existing file. The grid interpolates recorded observations at
their recorded heights. It does not perform continuation, recover a magnetic
source or establish field accuracy.

Tie offsets use training ties only. Held-out ties evaluate the offsets.
The whole-flight interpolation score after leveling uses values corrected
with training ties, including for held-out flights. This dependence limits
the interpretation of that score. The original CSV and the correction and
leveling receipts should be reviewed together.

## Source-bound regression

Set `GEOPHYSICS_AMARGOSA_ARCHIVE` to the pinned USGS OFR 00-188
`amargosa.xyz.gz` under the external data root, then run
`python -B -m pytest -q -p no:cacheprovider tests/data/test_magnetic_supplied_pipeline.py`.
The test verifies the archive pin through the existing source adapter,
selects the reviewed ROI and checks the derived CSV digest and blocked-line
metrics. The provider-levelled channel is eligible for interpolation only.
The adapter orders each representative segment along its fitted spatial axis;
this is not a verified acquisition-time sequence. Its radar clearance does
not establish a common sensor elevation datum.
This regression reuses the known ROI and holdout and supplies no independent
field validation. Without the environment variable the archive test is skipped.
