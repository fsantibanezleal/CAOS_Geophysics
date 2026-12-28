# M02 supplied field intake

This local workflow seals the geometry and spatial split before opening the
measurement file. It creates the native ordinary-L2 development request used
by the [M02 planner](../design/features/m02-survey-inversion/design.md).
It does not apply gravity corrections, fit a model, score the outer partition,
certify evidence or establish field eligibility. In particular, the Truxton
station SD is not CBA uncertainty. Its existing screening remains separate.

## Inputs

Keep inputs, outputs and temporary files outside the checkout. Set
`GEOPHYSICS_LOCAL_DATA_ROOT` to the external dataset directory and
`GEOPHYSICS_LOCAL_TEMP_ROOT` to an external temporary directory on the same
volume. On the current device use `E:/_Datos/CAOS_Geophysics` and
`E:/_Temp` respectively. Use absolute input paths below the data root.
Archive and receipt names must be new. Keep the original provider files and
any M01 processing receipts under their applicable rights.

Prepare these files without inspecting the held-out measurements:

* `geometry.csv`: UTF-8, no BOM, LF endings and final LF. Exact header
  `station_id,group_id,east_m,north_m,up_m,excluded,reason,background_mgal_up`.
  Coordinates are already in the documented local metric ENU frame. Use
  `true` or `false` for exclusion, with a reason exactly when excluded.
  Background is fixed upward-positive mGal, including an explicitly justified
  zero where appropriate. Missing geometry, duplicate station identities or
  positions, and insufficient spatial coverage are rejected by the planner.
* `metadata.json`: schema `gravity-m02-field-metadata-1` with exactly
  `schema,source,mesh,split,prior,noise,evidence`. The `source` keys are the
  [native planner source keys](../../data-pipeline/gravity_survey_l2.py).
  Use `field` or `user_upload` for source kind, and
  `m01_declared_derivative` or `provider_declared_derivative` for processing
  kind. Bind `raw_sha256` and `raw_bytes` to the exact acquisition CSV.
  Declare actual rights, citation, datums, reference description and original
  acceleration unit and sign. `transform_sha256` and `processing_sha256` bind
  the geometry and processing evidence records below. `normalization_sha256`
  is the SHA-256 of the canonical normalization recipe.
* `mesh` contains `origin_m,hx_m,hy_m,hz_m,active`. Use the reviewed
  continuous surface and active-cell policy to derive the boolean mask.
  `split` contains `policy,block_origin_m,block_size_m,buffer_m,seed`.
  The policy is `blocked-hash-3fold-sealed-1` and seed is 104729. Choose
  physical block and buffer sizes before examining values.
* `prior` contains `lower_kg_m3,upper_kg_m3,start_kg_m3,reference_kg_m3`
  arrays in active-cell order, `density_scale_kg_m3`, three positive
  `lengths_m`, `basis`, `reference_in_smooth: true` and
  `spatial_weights: "none"`. Bounds are strict and start/reference must lie
  inside them. Use a JSON decimal for the density scale and buffer.
* `noise` contains `kind` (`diagonal_sd` or `full_covariance`), `basis`
  (`measured_gaussian` or `propagated_independent_gaussian`), `citation`
  and `cross_partition_dependence: "declared_absent"`. An assumed percentage,
  instrument repeat scatter or an accuracy bound does not establish this basis.
* `evidence` maps each topic below to the SHA-256 of its exact JSON record.
  Put records in the evidence directory as `<sha256>.json` and their supporting
  files as `<sha256>.bin`. Each supporting file is limited to 16 MiB.

Each evidence record has `schema: "gravity-m02-field-evidence-1"`, `topic`,
`source_id`, `raw_sha256`, `statement`, `details` and `attachments`.
The source ID and raw hash must match the manifest. Attachments map the
following role names to hashes of actual supporting documents.

| Topic | Required attachment roles | Exact details |
| --- | --- | --- |
| rights | licence | `rights` matching source |
| geometry | survey_geometry, transform | `geometry_sha256,horizontal_reference,vertical_reference,surface_policy,projection_error_assessment` |
| processing | correction_history, parent_lineage | `processing_kind,quantity,reference_description,normalization,corrections` |
| uncertainty | uncertainty_model | All four noise fields plus `original_unit,covariance_sha256` |
| background | background_definition | `geometry_sha256,quantity` with quantity `fixed_gz_up_mgal` |
| prior | prior_basis | `prior_sha256` |
| independence | split_basis | `split_sha256,basis` with basis `declared_absent` |

Geometry and background hashes cover the exact geometry CSV. Prior and split
hashes cover their canonical JSON. The processing `corrections` object must
contain `normal_gravity,tide,drift,elevation,plate,terrain,reference`. Each
has `state` (`applied_upstream` or `not_applicable`) and a substantive
`basis`. Reject unresolved or already double-corrected data. Parent lineage
must identify original bytes and the signed correction mapping, including
M01 receipts where applicable. The adapter never reapplies those corrections.

Canonical JSON is UTF-8 with sorted keys, no whitespace, no nonfinite numbers,
and Python JSON number encoding. Use `canonical`, `sha` and
`normalization(unit, positive)` in `gravity_m02_field_intake.py` to
generate hashes and the exact normalization object. Supported units are
`mGal`, `microGal` and `m/s2`; sign is `up` or `down`. The recipe
converts once to upward-positive mGal. Record the actual projection and vertical
datum error assessment against observation SD in the geometry evidence.

## Seal and hand off

The acquisition CSV has header `station_id,gravity,sd` for diagonal SD or
`station_id,gravity` for full covariance. Preserve geometry station order.
Values and SDs use the declared original unit. For full covariance supply JSON
with `station_ids` and a square `values` matrix in original squared units.
The uncertainty record binds its byte hash; for diagonal SD use null.
The matrix is limited to 512 stations and must be symmetric positive definite
without jitter. Cross terms between development and outer, or fold fit and
validation, contradict this intake's declared independence and are rejected.

```powershell
$d = $env:GEOPHYSICS_LOCAL_DATA_ROOT
$common = @('--metadata', "$d/metadata.json", '--geometry', "$d/geometry.csv",
            '--evidence-dir', "$d/evidence")
python -B scripts/run_m02_field_intake.py seal @common --output "$d/seal.json"
```

Retain the seal in independently timestamped custody before accessing
measurements. The seal binds metadata, evidence, geometry and the native
development/outer/embargo/fold assignments. The tool cannot establish when
someone first saw the data.

```powershell
$handoff = @('--seal', "$d/seal.json", '--acquisition', "$d/acquisition.csv",
             '--receipt', "$d/handoff.json", '--archive', 'development.gza')
python -B scripts/run_m02_field_intake.py prepare @common @handoff
python -B scripts/run_m02_field_intake.py verify @common @handoff
```

Add `--covariance "$d/covariance.json"` to both commands when needed.
The CLI verifies the seal before opening acquisition bytes. It hashes the
whole file for custody and reads station identities for alignment. It converts
only development observations and SDs to numbers. Outer values are not
numerically parsed or included in the archive. For full covariance, the
covariance matrix is checked separately and only the development block is
handed off. Keep the outer observations in separate custody for a later,
independently authorized evaluation.

The resulting `development.gza` is a native
`gravity-survey-l2-calibration-request-1` archive. After scientific review
of the evidence, the existing local workflow can consume it:

```powershell
python -B data-pipeline/gravity_workflow_io.py calibrate --input development.gza --output calibration.gza
```

The handoff receipt binds the native request digest and remains
`independent_review_required`. Hash matches do not verify the scientific
contents of attachments, a real independent acquisition, or the accuracy of
the surface and prior. Geometry remains conditional. The native planner and
calibration enforce their own resource and numerical gates. No field
acceptance, outer evaluation or publication follows from preparation.

## Inspect the seal in the workbench

Open the workbench and choose **Inspect supplied M02 field intake**. Select the
metadata, geometry, native seal and hash-named evidence records and supporting
files. The browser checks their byte hashes, declared source and correction
links, and the recorded partition structure. The map identifies development,
outer, buffer and excluded stations. Select a station to inspect its group and
development validation fold.

After the seal passes, optionally select the acquisition and, for full
covariance, its bound JSON. The custody check hashes the files without decoding
gravity or uncertainty values. It does not generate a native archive. Use
the CLI above to replay the planner, validate numerical uncertainty and create
the development handoff. The browser cannot authenticate documents or verify
when the seal was created. Missing or changed files require recovery from
custody or a new prospectively sealed study.

## Rejection and recovery

For a digest mismatch, recover the original bytes from custody. For changed
geometry, correction history, uncertainty or split policy, start a new
prospectively sealed study and retain the old receipt. For missing covariance,
unsupported correction state or unknown datum, obtain source evidence before
trying again. Do not substitute guessed SDs, silently fix covariance or
relabel an existing Truxton screen. An interrupted publication can leave an
archive without a receipt. Preserve it for inspection and use new output
names for a fresh preparation.

The focused [tests](../../tests/data/test_m02_field_intake.py) use authored
software controls only. They exercise the native planner, sealed numeric
boundary, covariance scaling and rejection, and archive reproduction.
