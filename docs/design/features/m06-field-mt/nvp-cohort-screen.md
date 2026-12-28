# Newer Volcanic Province field screening

The [AusMT survey](https://ausmt.auscope.org.au/surveys/newer-volcanic-province-2019)
lists 49 stations, open access and CC BY 4.0. The catalogue metadata attributes
the survey to Adelaide University and links the underlying collections.
The [collection DOI](https://doi.org/10.25914/xswv-5069) and
[second collection DOI](https://doi.org/10.25914/pa35-es20) are retained in
the source manifest with contributor and provenance information. Cite the
provider and contributors when using the transfer functions.

## Predeclared protocol

The cohort is all 49 catalogue stations with licensed EDI files, ordered by
station name. No tensor scores or provider dimensionality labels selected
stations. The manifest binds the catalogue and download index, each station
record and each original EDI by SHA-256. Discovery verifies the station
record's source identity and licence. Acquisition verifies every EDI.

The frequency plan sorts each source grid ascending and withholds indices
4, 9, 14 and so on in sorted order. It records original indices and source
hashes. The frozen plan pin binds the whole cohort and partition before
screening. The unchanged complex 1D gate uses every original frequency and
the existing conservative variance policy with WRMS threshold 3. The frame
and independent community-parser checks remain mandatory. The gate therefore
uses the full grid for eligibility. Individual held-out departures are
omitted from the screen receipt, and held-out responses must never select
inverse parameters. This is a model-selection holdout, not a blind test
of dimensionality.

Passing the necessary screen does not establish absolute impedance units,
time sign, variance convention or geological truth. A field inverse requires
the separate reviewed M06 amendment and documented source conventions.
No failed station is repaired by trimming frequencies or changing errors.

## Reproduction

Use the pipeline environment with `mt-metadata==1.0.10`. The following
commands write source data and receipts outside the checkout.

~~~powershell
$d = 'E:/_Datos/CAOS_Geophysics'
python -B data-pipeline/m06_nvp_field_screen.py acquire --data-root $d
python -B data-pipeline/m06_nvp_field_screen.py plan --data-root $d --output E:/_Temp/nvp-plan.json
python -B data-pipeline/m06_nvp_field_screen.py screen --data-root $d --plan E:/_Temp/nvp-plan.json --output E:/_Temp/nvp-screen.json
~~~

Outputs must be new files. Provider changes or changed source bytes fail
closed. The pinned plan has 519 held-out frequencies across the cohort.
The screening receipt is QC evidence and does not contain a fitted model.

## Observed outcome

The frozen 49-station cohort yielded 43 complete tensor comparisons and
six numeric-block rejections. Of the 43, 42 failed the unchanged complex
1D gate. F7 passed the tensor gate with WRMS values 2.6223 (xx), 2.3837
(yy) and 1.4709 (antisymmetry). It failed the frame gate. Its MTSECT
contains only SECTID and NFREQ, and the file has no measurement headers.
All 43 tensor-scored files failed the required EX frame declaration.
The six numeric rejections were B3, C4, C6, C9 and D2 for ZXXR and D5
for ZYXR. No station cleared the complete gate.

The source-bound plan and full QC receipt are retained outside Git under
`E:/_Datos/CAOS_Geophysics/m06-nvp-2019-receipts/`. Their SHA-256 digests
are shown below. These are local evidence digests, not provider signatures.

| Receipt | SHA-256 |
| --- | --- |
| frequency-plan-v1.json | `59450243a5d242ec653a40f5fdbdb2aa03125c921c8b8cdb307eeb115d21d9ce` |
| screen-v1.json | `02b931dae14c5a36d450eb2d96a5525cfd255fbf4491c419ea5eed23b609d8c3` |

The full-grid gate necessarily includes the held-out frequencies. Individual
held-out departures are omitted from the receipt. No field inverse,
held-out prediction score or geological truth was produced. F7 cannot be
admitted by inventing channel orientations. Provider documentation of the
frame and absolute conventions would be needed for a separate reviewed
source amendment.
