# Magnetic reference-channel corrections

The browser and Python implementations accept aligned total, base, base-reference and main-field values in nT. They calculate the diurnal difference as base minus base reference, subtract it from total field, then subtract the supplied main field. Independent channel standard deviations propagate as the square root of the sum of squared deviations. The reference and original byte hash accompany the browser correction receipt.

The calculation does not evaluate IGRF, align timestamps, remove lag, level lines or estimate shared covariance. Supply references evaluated at the observation time and location. The M03 interpolation handoff uses the corrected anomaly and retains the correction receipt in the combined export. Its interpolation remains unweighted by these marginal uncertainties.

The native implementation is `data-pipeline/magnetic_reference_correction.py`. Focused controls are `tests/data/test_magnetic_reference_correction.py` and `frontend/src/api/magnetic-field-correction.test.ts`. Their synthetic controls verify the arithmetic and rejection behavior. Field suitability remains dependent on the supplied channels and their references.

Run the local calculation with a new output path outside the checkout.

```powershell
python data-pipeline/magnetic_reference_correction.py --source E:\_Datos\survey.csv --reference "Base station and main-field model references" --independent --output E:\_Temp\magnetic-correction.json
```
