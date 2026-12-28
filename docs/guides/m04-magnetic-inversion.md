# Invert a supplied magnetic survey

M04 fits induced susceptibility to declared secondary ENU components, linear TMI
or exact total-field anomaly. It requires projected local ENU coordinates in
metres, a declared vertical datum, a uniform inducing field and justified noise.
It cannot infer corrections, coordinate transforms, uncertainty or remanence.
The examples below use authored synthetic data. A low residual alone does not
identify a geological model. Field acceptance and server execution remain closed.

## Prepare your own input

Set `GEOPHYSICS_LOCAL_DATA_ROOT` to an existing external data directory on E:.
Use the pipeline Python environment. From the repository root, export a complete
example to a new directory, then inspect both files before adapting them.

```powershell
$env:GEOPHYSICS_LOCAL_DATA_ROOT = 'E:\_Datos\CAOS_Geophysics'
$py = 'E:\_venvs\_Web_Projects__CAOS_Geophysics__.venv-pipeline\Scripts\python.exe'
& $py scripts/export_m04_intake_example.py --output-dir E:\_Datos\CAOS_Geophysics\m04-example
& $py data-pipeline/run_magnetic_survey.py intake --metadata E:\_Datos\CAOS_Geophysics\m04-example\metadata.json --table E:\_Datos\CAOS_Geophysics\m04-example\acquisition.csv --output-dir E:\_Datos\CAOS_Geophysics\m04-intake
& $py data-pipeline/run_magnetic_survey.py run --request E:\_Datos\CAOS_Geophysics\m04-intake\request.json --original E:\_Datos\CAOS_Geophysics\m04-intake\observations.csv --output-dir E:\_Datos\CAOS_Geophysics\m04-result
```

Replace the example source identity, rights, citation, frame, field, noise
basis, mesh, prior and partition settings with verified survey metadata. The
frame origin and mesh/prior vectors in intake metadata are plain numeric arrays.
Prior bounds and start/reference may be scalars or one value per active cell.
The CSV header is `row_id,group_id,easting_m,northing_m,up_m,qc_reason,value_nT,sd_value_nT`
for scalar quantities. For `secondary_enu_nT`, replace the last two columns with
`E_nT,N_nT,U_nT,sd_E_nT,sd_N_nT,sd_U_nT`. For `recorded_utc`, insert
`timestamp_utc` immediately after `qc_reason`. Use UTF-8 and LF. Every original
row is retained, including QC exclusions. Allowed reasons are `accepted`,
`missing_physical_metadata`, `invalid_measurement`, `provider_qc_excluded` and
`geometry_ineligible`. Supply finite numeric values even for excluded rows.
The intake currently supports diagonal standard deviations only. For a full
covariance use the [closed request contract](../design/features/m04-survey-inversion/contracts.md).

Intake writes a normalized observation CSV and a receipt hashing both inputs.
Keep the source table, metadata and receipt together. The normalized CSV is the
solver's bound original. Run `python data-pipeline/run_magnetic_survey.py verify-intake --metadata <metadata.json> --table <acquisition.csv> --intake-dir <intake-dir>`
to reproduce and verify all three intake files. Review geometry and rights before running. The solver
uses sealed spatial groups, buffered development folds and a one-time outer
evaluation. Failed folds remain in the matrix. Repeating `run` verifies completed
receipts; an interrupted outer evaluation with only an intent is refused.
The per-fit cap defaults to 120 seconds. The complete matrix can take much longer.

## Inspect the result

Open Workbench → Inspect a local M04 inversion result. Select
`m04-result/result-view.json` and `m04-intake/observations.csv`. Inspect signed
residuals, original source groups, the 3D susceptibility volume, resolution and
sensitivity. The browser verifies hashes and displays the exported calculation.
Sensitivity and local fixed-objective resolution do not quantify posterior
uncertainty. A completed run does not establish field validity or online admission.

For measured field context, the [Madoi observation explorer](m04-madoi-observations.md)
shows the licensed anomaly grid and surface rock measurements. Its missing
receiver elevations and noise model prevent admission to this inversion.
