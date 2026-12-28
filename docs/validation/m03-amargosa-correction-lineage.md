# M03 Amargosa correction lineage

The private processing lane audits the full Sander Geophysics / USGS OFR 01-0145
1999 Amargosa archive against the source ledger before selecting a regional
window. It uses the existing track grouping and records the representative
source IDs and discarded segments. The 150-byte archive is distinct from the
71-byte OFR 00-188 teaching archive. The ledger permits local processing only;
do not redistribute the receipt or source arrays without rights clearance.

For each retained source record the receipt reports successive channel
differences in nT: diurnally corrected minus uncorrected, IGRF removed minus
diurnally corrected, and levelled minus IGRF removed. These are differences
between published channels, not independently reproduced corrections. The
remote magnetic channel can be missing; it is not a substitute for an aligned
base reference and independently justified uncertainty channels. The reference
correction routine therefore cannot reconstruct this source's upstream steps.

Radar clearance is height above terrain, and the reported GPS elevation is
not a documented magnetometer trajectory. Neither is used to admit a physical
crossing comparison. By default no residual fit is computed. The optional fit
requires an independently established sensor trajectory, a common vertical
datum, a maximum crossing height difference and a maximum segment length.
It uses the provider's IGRF-removed channel before final levelling, fixed tie
values and constant flight offsets estimated from training ties only. It reports
held-out supported crossings separately. The fit is diagnostic: it never
applies offsets to the provider-levelled channel. Height agreement alone does
not establish equal field at a crossing; terrain, navigation, time variation,
interpolation and tie reliability remain assumptions.

## Run locally

Use the pinned archive already supplied under the external data root. The
destination must be a new file under that root; its parent must exist.

```powershell
python data-pipeline/magnetic_amargosa_lineage.py --input "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/downloads/usgs-ofr-01-0145-amargosa/amar_xyz.gz" --data-root "$env:GEOPHYSICS_LOCAL_DATA_ROOT" --output "$env:GEOPHYSICS_LOCAL_DATA_ROOT/lineage-v1.json"
```

For a separately measured trajectory, add `--sensor-trajectory <file>`,
`--heldout-tie <track-id>` (repeat as needed), `--max-height-difference <m>`
and `--max-segment-length <m>`. The trajectory JSON must have exactly these
fields: `schema` (`amargosa-sensor-trajectory-1`), `source_sha256`,
`vertical_datum`, `reference`, `sensor_position_basis` (the literal
`magnetometer sensor elevation in metres`), and `heights`. Each height entry
contains `source_record_index` and `sensor_elevation_m`. Supply exactly the
selected track records identified in the first receipt. The reference must
establish the sensor position, alignment and datum; the program checks the
declaration and record binding, not the truth of the external survey evidence.
No such trajectory is established for the pinned source by this procedure.

The output records the source hash, rights, selection, channel order and any
trajectory hash and fit settings. A source hash mismatch, missing trajectory
record, oversized segment or unknown held-out tie stops processing. This is
local QC and provenance, not a field validation of a new correction, an
inversion, or a release acceptance.

## Scoped evidence

The pinned full archive (SHA-256
`2e0363ef28c9ea146ec8a9b08378075a87a38945c1adb34cb1ff1fdb05d428f0`)
was scanned locally. The default window contained 13,231 records; the track
selection retained 11,948 records across 12 flight and 4 tie tracks. The
private receipt SHA-256 was
`a50655a9ae87ed67929e3b9b94933b994c593f2061ee8b1cb8c9942f9799d86e`.
No residual fit was run on the field data: no independent sensor trajectory
was supplied. Focused synthetic tests cover the conditional fit, height and
segment exclusions, and source binding.
