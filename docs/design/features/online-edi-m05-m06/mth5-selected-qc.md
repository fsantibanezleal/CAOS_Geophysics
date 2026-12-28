# Selected MTH5 time-series QC

The local adapter reads a selected survey, station, run and channel window
from an original MTH5 v0.2.0 file. The
[MTH5 hierarchy](https://mth5.readthedocs.io/en/latest/source/usage_v2.html)
and [versioned example](https://mth5.readthedocs.io/en/latest/examples/notebooks/v0.2.0_example.html)
describe the source layout. The adapter uses h5py 3.14.0 and NumPy 2.2.6.
It does not estimate transfer functions or infer a layered earth model.

## Input

Supply a SHA-256 of the original file and an explicit selection JSON. For
example, the following selects 40 samples per channel at 100 Hz. Replace
the values with the actual source declarations.

~~~json
{
  "survey_id": "survey",
  "station_id": "S1",
  "run_id": "R1",
  "start_utc": "2024-01-01T00:00:00.200000Z",
  "end_utc": "2024-01-01T00:00:00.600000Z",
  "sample_rate_hz": 100,
  "channels": [
    {"component": "hx", "units": "nT", "azimuth_deg": 0, "tilt_deg": 0},
    {"component": "hy", "units": "nT", "azimuth_deg": 90, "tilt_deg": 0}
  ]
}
~~~

The request uses a half-open time window. Source channel end times identify
the final sample. Station, run and channel identities and time extents must
agree with the HDF5 attributes. The station must declare WGS84 location and
geographic orientation. Channel type, units, azimuth, tilt and sample rate
must match the request. Supported components are lowercase `ex`, `ey`,
`hx`, `hy` and `hz`. Electric units are `mV/km` or `counts`; magnetic units
are `nT` or `counts`. Counts remain counts. No response or coordinate
transformation is applied.
The exact MTH5 metadata spellings `nanoTesla`, `milliVolt per kilometer`
and `digital counts` are accepted as unit aliases. The receipt preserves
the source spelling.

## Run

Use the pinned local environment and a new output directory under
`E:/_Temp` or `E:/_Datos`.

~~~powershell
$source = 'E:/_Datos/your-source.h5'
$hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
python -B data-pipeline/mth5_selected_qc.py --source $source --sha256 $hash --selection E:/_Temp/selection.json --output E:/_Temp/mth5-qc-run
~~~

The output contains `samples.npz` with the selected original numeric arrays
and `qc.json` with source and selection hashes, channel paths, sample offsets,
per-channel hashes and descriptive statistics. Sample hashes use the original
numeric dtype in little-endian byte order. Keep the original file with its
receipt. The adapter reads the source twice for identity verification and
never opens it for writing. Existing output directories are refused.

## Boundaries

The source is limited to 200 MiB, each selected window to 16–100,000 samples
per channel, and at most five channels. Selected channels must be local
one-dimensional numeric datasets. External and soft links, virtual datasets,
external storage, unsupported filters, oversized chunks, missing metadata,
off-grid times and nonfinite selected samples are rejected. Constant channels
are flagged in the receipt. Unselected channels are not evaluated.

This is a strict subset of MTH5. Version 0.1.0 and layouts requiring alternate
units, frames, resampling or inferred metadata are rejected. A successful
receipt establishes bounded time-series QC only. It does not verify instrument
calibration, infer impedance, establish 1D eligibility or authorize a solver.
The raw API envelope remains separate from this scientific adapter.

The focused tests construct local HDF5 fixtures using the documented hierarchy
and exercise source preservation, export, metadata mismatch, malformed trees,
links and invalid samples. The optional writer test also creates a file with
MTH5 0.6.8 and checks selected magnetic and electric samples and metadata
through the independent h5py reader. Install the versions in
`data-pipeline/requirements-mth5-qc-oracle.txt` to run that check.
Writer interoperability does not establish field-data calibration.
