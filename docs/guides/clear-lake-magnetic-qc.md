# Clear Lake author magnetic grid QC

This local workflow implements the R-004 derivative boundary for the
[Clear Lake author archive v2](https://zenodo.org/records/16975696).
The ledger records CC BY 4.0 for this version and attributes the underlying
[USGS Bartlett Springs release](https://doi.org/10.5066/P90F5TGH).
The author compilation is not the original USGS attachment or a flight/tie-line
survey. See the [source review](../research/bartlett-source-review-2026-10-03.md).

## Run

Set `GEOPHYSICS_LOCAL_DATA_ROOT` to an external working-data directory.
First acquire and select the pinned archive with the
[existing intake](11_potential_source_intake.md). Then run

```powershell
python data-pipeline/clear_lake_magnetic_qc.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT
```

The command reads only the selected `data/aeromagnetic_data.csv` member.
It checks its 28,531,313-byte size and SHA-256 against the ledger while
streaming. It does not verify the ZIP again. The output is a content-addressed
JSON under `data/raw/processed/clear-lake-author-potentials-v2/` in the external
root. Identical output is reused and differing existing bytes are rejected.
The derivative includes the member and declared archive identities, citation,
rights statement, implementation hash and settings. Retain the original
archive and member with their acquisition receipts. Nothing is published.

## Interpretation

The exact CSV header is `,easting,northing,TFMA,zone`. The original row order
remains in the pinned file. The summary counts rows and flags missing/nonfinite
values and out-of-range coordinates, zones or values. It retains up to 1,000
flag examples by one-based data-row number and reports truncation. Rows with
flags do not contribute to tile statistics. Malformed records fail the run.
Tiles group by the source zone and floor of each coordinate divided by 5,000;
the coordinate units and complete reference frame are not independently
established by this adapter. Each tile reports count and mean/min/max of the
source TFMA column. These are spatial summaries, not uncertainty estimates.

No sensor elevation, datum transformation, levelling, line roles, measurement
errors or geological truth are inferred. No correction or inversion is run.
The output is ineligible for modelling until independent quantity, frame,
height, lineage and error requirements are satisfied. A compiled grid cannot
supply independent flight/tie crossovers.

The stream is limited to 32 MiB, 1,500,000 rows, 4,096 bytes per record and
4,096 tiles. Focused controls run with
`python -m pytest tests/data/test_clear_lake_magnetic_qc.py`.
