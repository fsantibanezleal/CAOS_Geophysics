# Magnetic reference-channel corrections

The browser and Python implementations accept aligned total, base, base-reference and main-field values in nT. They calculate the diurnal difference as base minus base reference, subtract it from total field, then subtract the supplied main field. Independent channel standard deviations propagate as the square root of the sum of squared deviations. The reference and original byte hash accompany the browser correction receipt.

The supplied-channel mode requires a main field evaluated at the observation time and location. The IGRF-14 mode instead evaluates the model at each supplied WGS84 geodetic position, ellipsoidal height in km and decimal year. Both modes require independently supplied channel standard deviations, including main-field uncertainty. Neither aligns timestamps, removes lag, levels lines or estimates shared covariance. The M03 interpolation handoff uses the corrected anomaly and retains the correction receipt in the combined export. Its interpolation remains unweighted by these marginal uncertainties.

IGRF-14 uses Schmidt semi-normalized degree 13 coefficients, linear interpolation between five-year epochs, and the published 2025–2030 secular variation. The implementation converts WGS84 geodetic positions to geocentric coordinates, synthesizes north/east/down components, then rotates them back to geodetic axes. The bounded interface supports 1900–2030 and ellipsoidal heights −1 to 600 km. The model represents the internal main field and excludes local crustal and external fields. It is not a measurement of local field uncertainty.

The [IAGA coefficient release](https://doi.org/10.5281/zenodo.14218973) is CC BY 4.0. The [NOAA copy](https://www.ngdc.noaa.gov/IAGA/vmod/coeffs/igrf14coeffs.txt) is bundled unmodified at `frontend/src/data/igrf14coeffs.txt`, SHA-256 `8f8d88403028fc4ee92c4f38d97b46e0a87e2cfc496045b43c9e26c1d6b0903c`. The IAGA evaluation library at [2899280](https://github.com/IAGA-VMOD/IGRF14eval/blob/2899280ffbec7cae12e19fbcaa04ed9609092729/src/sha_lib.py) supplied independent reference values for the native and browser controls. No evaluation code is bundled.

The [USGS marine magnetic processing metadata](https://cmgds.marine.usgs.gov/catalog/pcmsc/DataReleases/CMGDS_DR_tool/DR_P9UELSBU/2017-686-FA_magnetics_metadata.html) describes the residual as the observed minus main field, adjusted by the base departure. The [USGS aeromagnetic processing description](https://pubs.usgs.gov/of/2007/1247/html/afghan_dataproc.html) explains the time-varying base-station contribution. Provider-processed channels must not be corrected a second time. The implementation requires an explicitly supplied reference level and main-field value for each row.

The native implementation is `data-pipeline/magnetic_reference_correction.py`. Focused controls are `tests/data/test_magnetic_reference_correction.py` and `frontend/src/api/magnetic-field-correction.test.ts`. Their synthetic controls verify the arithmetic and rejection behavior. Field suitability remains dependent on the supplied channels and their references.

Run the local calculation with a new output path outside the checkout.

```powershell
python data-pipeline/magnetic_reference_correction.py --source E:\_Datos\survey.csv --reference "Base station and main-field model references" --independent --output E:\_Temp\magnetic-correction.json
```

Add `--igrf14` for a CSV with `latitude_deg,longitude_deg,ellipsoidal_height_km,decimal_year` instead of `main_field_nt`. Retain `main_field_sigma_nt` as a separately justified input. The receipt includes the evaluated coordinates, field components and coefficient identity.
