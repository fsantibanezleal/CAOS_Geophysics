# M07 field qualification — Krause Springs ERT1

Review 2026-12-27. The [USGS release](https://doi.org/10.5066/P91Z1HKN) by
Ikard, Casarez, Pasley and Payne (2023) is marked [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)
in the [USGS record](https://www.usgs.gov/data/self-potential-electrical-resistivity-tomography-and-water-temperature-and-electrical).
The 2019 survey is independent of Slagdump. USGS describes four reciprocal
Schlumberger profiles measured with an IRIS Syscal Pro Switch 96. The term
*reciprocal Schlumberger* describes the array arrangement and does not by itself
establish repeated reciprocal measurements.

## Source identity and scope

The [release ZIP](https://sciencebase.gov/catalog/file/get/61804cb1d34e9f2789e01bce)
was downloaded to external storage. It was 6,144,588 bytes with SHA-256
`3530f72157f7170a6f7f48b34f34af27a6518648c55998cb078df3b1e67c4827`.
This is the locally observed digest, not a publisher-signed checksum. The audit
pins the archive and three members, including the nested Res2DInv inputs. ERT1
is `ERT1_RES2DINV_Input.Dat`, 217,413 bytes, SHA-256
`d18e8617c1d2a38a0cae3908c3bfb9b775d4475aae2bd5c9e2295e2e8261ecb8`.
The surface-electrode CSV is named `Electrical_Restivity_Tomography_Data.csv` in
the downloaded archive. The code preserves its actual spelling in the member pin.
The [USGS metadata](https://data.usgs.gov/datacatalog/metadata/USGS.61804cb1d34e9f2789e01bce.xml)
describes NAD83 coordinates, NAVD88 elevation, and GPS precision. GPS precision
is positional uncertainty, not an electrical measurement error.

`data-pipeline/ert_krause_inventory.py` verifies the archive and member hashes,
parses the ERT1 general-array input and its separate topography, and joins the
84 electrode records to the GPS table. It preserves signed values and source
order while checking all electrode references. It reports exact unordered
current/potential pair exchanges, ignoring electrode polarity. No data are
extracted, corrected or inverted. Other profiles and the proprietary input
format beyond this specific layout are outside the parser's scope.

## Observed qualification limits

ERT1 contains 3,442 values, including 1,474 negative values, and no exact
reciprocal pair exchanges under this geometry check. The header declares
apparent resistivity. The signs are retained without interpreting them as
resistance or repairing the source. The GPS and profile CSVs agree on the
electrode coordinates, but all 84 elevation values differ by more than 0.1
in their declared metre units. GPS minus profile numeric differences range
from 482.2 to 511.4. The first pair is 735.6 versus 224.2, suggestive of a
possible unit issue. Both columns are labelled metres NAVD88. No conversion
is authorized by the metadata, so none is applied. The Res2DInv topography
is retained separately and is not substituted for either CSV.

The source does not establish electrical measurement uncertainty in this
input. No independent holdout score, calibrated noise estimate, accepted
inversion or geological truth is claimed. Resolve the elevation discrepancy
with authoritative source clarification and establish a defensible error model
before a field inversion. A prospective spatial split must account for shared
electrodes and acquisition. M07 and R-008 remain open.

## Reproduce

Download the original release to `E:/_Datos/CAOS_Geophysics/sources/usgs-krause-springs-ert/release.zip`.
Run `python -B data-pipeline/ert_krause_inventory.py <release.zip>`.
Set `GEOPHYSICS_KRAUSE_ARCHIVE` to the same absolute path to include the real
source in `python -B -m pytest -q -p no:cacheprovider tests/data/test_ert_krause_inventory.py`.
The tests also cover malformed geometry, nonfinite values, tampered source
identity and the distinction between array geometry and reciprocal pairs.
