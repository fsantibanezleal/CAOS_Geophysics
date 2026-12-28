# Madoi magnetic observations

The [Madoi data release](https://doi.org/10.5281/zenodo.14942171) by Jiao, Liguo
contains a UAV magnetic anomaly grid and field rock susceptibility measurements.
The release is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The source manifest in `data/m04-madoi-source.json` pins the original workbook
bytes, download URLs and attribution. The browser opens the derived projection
from the M04 workbench under **Explore Madoi magnetic observations**.

The grid contains 14,112 cells. The adapter retains 7,192 observations and
masks 6,920 cells with the source's -1e32 sentinel. The workbook does not
declare the anomaly unit, so the map preserves the stored values without
assigning a unit. Rock means are converted from 10⁻³ SI to SI. The 36
measurement records are retained in the table, including two without coordinates.
Only the 34 geolocated records appear on the rock map. Select a table row to
inspect its value even when it cannot be mapped. The grid uses geographic
coordinates with a local longitude scale adjusted by the cosine of latitude.
The colour scale is shown separately for each layer.

## Reproduce the projection

Download the two original workbooks from the manifest into a directory on
`E:\_Datos`. With the product Python environment activated, run the following
from the repository root, substituting the source and new output paths.

```powershell
python data-pipeline/magnetic_madoi.py --source-dir E:\_Datos\CAOS_Geophysics\sources\m04-madoi-14942171 --output E:\_Temp\madoi-audit.json --browser-output E:\_Temp\madoi-browser.json
```

The command verifies workbook size and SHA-256 before reading and refuses to
overwrite existing output files. The browser projection's hash is recorded in
the manifest and checked at load time. Set `GEOPHYSICS_MADOI_SOURCE` to the
original directory to enable the source-reproduction test in
`tests/data/test_magnetic_madoi.py`.

## Interpretation boundary

The grid is a processed observation product. The release does not provide the
receiver elevations, declared inducing field or independent noise covariance
required by the M04 field-inversion contract. Surface rock measurements cannot
serve as a three-dimensional susceptibility truth model. These observations
support map inspection and independent surface context, not an accepted 3D
inversion or a measured inversion-error claim.
