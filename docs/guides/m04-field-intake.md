# Local M04 field intake

Use the [closed contract](../design/features/m04-survey-inversion/contracts.md)
and the [M04 guide](m04-magnetic-inversion.md) to prepare metadata. The new
[CLI](../../scripts/run_m04_field_intake.py) operates locally and never fetches
provider data. Set `GEOPHYSICS_LOCAL_DATA_ROOT` to your external data root.
Keep original provider files and transformation records under their applicable
rights. All output paths must be below that root.

## Seal geometry first

Provide the existing intake metadata JSON with `source.kind=field`, and a
geometry-only UTF-8 CSV with LF endings. The header is
`row_id,group_id,easting_m,northing_m,up_m,qc_reason`.
Append `timestamp_utc` when the metadata declares `recorded_utc`.
Use actual metric ENU coordinates, documented datum and transform, original
row/group identities and provider QC. The tool performs no coordinate
conversion or magnetic correction. Seal before examining measurements.

```powershell
$env:GEOPHYSICS_LOCAL_DATA_ROOT = 'E:/_Datos/CAOS_Geophysics'
python -B scripts/run_m04_field_intake.py seal --metadata E:/_Datos/intake/metadata.json --geometry E:/_Datos/intake/geometry.csv --output E:/_Datos/intake/seal.json
```

The seal binds the metadata, geometry bytes and deterministic partition.
Retain the seal in independent, timestamped custody. The tool cannot establish
when a person first saw the measurements.

## Screen evidence

Supply an evidence JSON with schema `magnetic-field-evidence-1`, the exact
`source_id`, and a `topics` object containing `rights`, `geometry`,
`inducing_field`, `processing`, `uncertainty` and `independent_holdout`.
Each topic has exactly `status` (documented, unknown or ineligible),
`citation`, `rationale` and `sha256`. Unknown evidence may use null SHA-256.
For a documented claim, place the actual supporting record in the evidence
directory as `<sha256>.bin` and supply its hash. Files are limited to 16 MiB.
The frame's `transform_sha256` must identify a supporting file in that directory.
The inducing-field topic hash must match `inducing_field.source_sha256`.

Include rights and original acquisition identity, metric datum and sensor
position lineage, uniform field magnitude/direction/epoch, upstream correction
recipes, measured or propagated uncertainty, and independently reserved
acquisition or justified partition independence. Conditional noise assumptions
and possible cross-partition dependence block this field screen. A documented
claim still requires scientific review. Preserve provider originals and any
upstream mapping separately.

```powershell
python -B scripts/run_m04_field_intake.py assess --metadata E:/_Datos/intake/metadata.json --evidence E:/_Datos/intake/evidence.json --evidence-dir E:/_Datos/intake/evidence
```

## Prepare and verify

The acquisition CSV repeats the sealed geometry columns in exactly the same
order and spelling, followed by `value_nT` for scalar quantities or
`E_nT,N_nT,U_nT` for secondary components. For diagonal noise append
`sd_` plus each component name. All SDs must be positive. For full covariance
omit SD columns and supply `--covariance` pointing to JSON with exactly
`row_ids`, `component_order` and `values`. Values are a flat row-major
matrix in nT², with receiver-major component ordering. The existing limit is
512 components. Symmetry, positive definiteness, conditioning and zero
cross-partition covariance are checked. No symmetrization, nugget or inferred
noise is applied.

```powershell
python -B scripts/run_m04_field_intake.py prepare --metadata E:/_Datos/intake/metadata.json --geometry E:/_Datos/intake/geometry.csv --seal E:/_Datos/intake/seal.json --acquisition E:/_Datos/intake/acquisition.csv --evidence E:/_Datos/intake/evidence.json --evidence-dir E:/_Datos/intake/evidence --directory E:/_Datos/intake/prepared
```

Add `--covariance E:/_Datos/intake/covariance.json` for full covariance.
Use the same arguments with `verify` in place of `prepare` to reproduce
the request, normalized observations and intake receipt byte for byte. The
output directory must be new for preparation. The solver request binds
`observations.csv`, a lossless projection of the supplied observation columns.
The intake receipt binds the full acquisition, metadata, geometry, seal,
evidence and covariance when supplied. Keep those inputs and the original
provider files and extraction evidence separately.

## Development calibration

After independent review of the documented evidence, use `calibrate` with
the same intake arguments and a separate external output directory. This
reproduces the intake before running the frozen development candidate grid.
It does not evaluate the outer partition.

```powershell
python -B scripts/run_m04_field_intake.py calibrate --metadata E:/_Datos/intake/metadata.json --geometry E:/_Datos/intake/geometry.csv --seal E:/_Datos/intake/seal.json --acquisition E:/_Datos/intake/acquisition.csv --evidence E:/_Datos/intake/evidence.json --evidence-dir E:/_Datos/intake/evidence --directory E:/_Datos/intake/prepared --output-dir E:/_Datos/intake/development
```

Include the same `--covariance` argument used during preparation if applicable.
Successful development calibration writes `field-calibration.json` with
hashes of the intake, request, observations, matrix and frozen refit. A failed
selection or refit returns exit code 3 and leaves the solver receipts for
inspection. Existing results must match their source-bound receipts on resume.
Development convergence does not establish predictive acceptance. A genuinely
independent field evaluation and scientific review remain necessary.
Preparation and verification do not certify field validity or admit online
execution. After independent review the local modelling workflow may consume
the prepared request through the separately invoked calibration and evaluation
commands below.

## Sealed evaluation and verification

After the development model is frozen, run `evaluate` with the same intake
arguments and `--output-dir` used for calibration. This reproduces the intake,
checks the calibration and frozen-model identities and consumes the reserved
partition once. Both the Newton exact-total and linear/component paths retain
an intent before reading reserved observations. Failed attempts retain custody
and cannot be retried against the same ledger entry. Use `verify-evaluation`
with the same arguments to verify the stored result without rescoring.

```powershell
python -B scripts/run_m04_field_intake.py evaluate --metadata E:/_Datos/intake/metadata.json --geometry E:/_Datos/intake/geometry.csv --seal E:/_Datos/intake/seal.json --acquisition E:/_Datos/intake/acquisition.csv --evidence E:/_Datos/intake/evidence.json --evidence-dir E:/_Datos/intake/evidence --directory E:/_Datos/intake/prepared --output-dir E:/_Datos/intake/development
```

For full covariance include the same `--covariance` file as in preparation.
The output reports measured development and outer metrics. A completed score
does not establish independent field validity, online admission or method
acceptance. Retain the original inputs and the external evaluation ledger.
