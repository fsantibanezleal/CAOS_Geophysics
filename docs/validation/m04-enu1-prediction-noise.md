# ENU1 prediction noise diagnostic

The [fixed-face diagnostic](../design/features/m04-survey-inversion/enu1-prediction-noise.md)
used the retained ENU1 geometry and the two saved development models.
It propagated the declared training noise to the development validation
locations without reading their observation values.

| Quantity | Original mesh | Vertical split |
| --- | ---: | ---: |
| Cells | 192 | 384 |
| Free cells on saved face | 51 | 48 |
| Effective fit degrees of freedom | 47.240 | 47.564 |
| Residual noise degrees of freedom | 96.172 | 96.062 |
| RMS predicted signal SD, nT | 0.79692 | 0.82219 |
| Maximum predicted signal SD, nT | 2.10266 | 2.17429 |

The vertical split has similar effective degrees of freedom and slightly
higher propagated training noise. Its previously measured validation RMS
of 2.82710 nT remains large. The diagnostic holds the active face and beta
fixed. It excludes bias, future measurement noise and changes in the
active set. The signal SD is an expectation under the declared noise law,
and does not partition the realized validation residual into causes.

No additional fitting or model selection was performed. The request parser
scans all tokens for contract validation. No observation values were
materialized for this calculation, including the sealed outer values.
The [Andamooka field review](../research/m04-andamooka-candidate.md) still
lacks the required uncertainty and inducing-field evidence. The numerical
diagnostic does not establish field eligibility or close M04 or R-008.

The retained receipt SHA-256 is
`489c37b653a1e8fef231d657e513c2fabca4cdbc04e2cf62f157be5ac43c2cd4`.
It records source and model hashes and the per-location signal SDs.
Two focused controls of the existing noise operator passed, including
comparison with a correlated-noise simulation.

```powershell
python -B scripts/check_m04_enu1_prediction_noise.py --original $enu1Directory --candidate $verticalDirectory --output E:/_Temp/enu1-noise-new.json
```
