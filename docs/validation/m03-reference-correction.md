# Magnetic reference-channel corrections

The browser and Python implementations accept aligned total, base, base-reference and main-field values in nT. They calculate the diurnal difference as base minus base reference, subtract it from total field, then subtract the supplied main field. Independent channel standard deviations propagate as the square root of the sum of squared deviations. The reference and original byte hash accompany the browser correction receipt.

The calculation does not evaluate IGRF, align timestamps, remove lag, level lines or estimate shared covariance. Supply references evaluated at the observation time and location. The M03 interpolation handoff uses the corrected anomaly and retains the correction receipt in the combined export. Its interpolation remains unweighted by these marginal uncertainties.

The [USGS marine magnetic processing metadata](https://cmgds.marine.usgs.gov/catalog/pcmsc/DataReleases/CMGDS_DR_tool/DR_P9UELSBU/2017-686-FA_magnetics_metadata.html) describes the residual as the observed minus main field, adjusted by the base departure. The [USGS aeromagnetic processing description](https://pubs.usgs.gov/of/2007/1247/html/afghan_dataproc.html) explains the time-varying base-station contribution. Provider-processed channels must not be corrected a second time. The implementation requires an explicitly supplied reference level and main-field value for each row.

The native implementation is `data-pipeline/magnetic_reference_correction.py`. Focused controls are `tests/data/test_magnetic_reference_correction.py` and `frontend/src/api/magnetic-field-correction.test.ts`. Their synthetic controls verify the arithmetic and rejection behavior. Field suitability remains dependent on the supplied channels and their references.

Run the local calculation with a new output path outside the checkout.

```powershell
python data-pipeline/magnetic_reference_correction.py --source E:\_Datos\survey.csv --reference "Base station and main-field model references" --independent --output E:\_Temp\magnetic-correction.json
```
