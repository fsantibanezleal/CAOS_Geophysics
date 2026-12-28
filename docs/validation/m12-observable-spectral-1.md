# M12 observable spectral shrinkage: negative pilot

The [preregistered protocol](../design/features/m12-velocity-validation/observable-spectral-protocol.md)
tests a materially different operation from the earlier nullspace correction.
It shrinks measured coefficients in the prior-whitened observable basis.
The zero-shrinkage limit reproduces the quadratic inverse before clipping.
The fixed noise threshold is motivated by orthonormal Gaussian shrinkage,
with no claim that wavelet guarantees apply to this geometry.

## Results

The 48 development and 48 independently seeded pilot cases were fixed before
execution. All methods used identical observations, geometry and bounds.

| Pilot method | Velocity RMSE (m/s) | Noisy Q-time RMSE (ms) | Clean Q-time RMSE (ms) |
| --- | ---: | ---: | ---: |
| Quadratic | 92.7958 | 2.08053 | 2.06020 |
| Single | 59.5167 | 0.91672 | 0.93762 |
| Cauchy8 | 50.7207 | 0.94683 | 0.90585 |
| TV8 | 55.6810 | 0.99932 | 0.96953 |
| Spectral | 111.6355 | 3.26444 | 3.20506 |

Spectral/Cauchy8 ratios were 2.20098 for velocity (95% paired interval
2.02992 to 2.42786) and 3.44777 for noisy time (3.32907 to 3.56862).
Spectral/quadratic ratios were 1.20302 and 1.56904. Both gates failed.
Development also worsened both metrics against quadratic. The spectral
estimator retained 52.23 of 128 coefficients on average in the pilot.

## Scientific boundary

The whitened operators have rank 128 and nullity 128. Pre-clipping pilot
mean squared row-space error increased from 11.4934 to 17.1461 in the
declared whitened coordinates. Nullspace error remained 12.4154 for both
estimators. No pilot clipping occurred. Shrinking the observable coefficients
did not recover the missing nullspace information and degraded the fit in
this experiment. The measurements do not rule out every spectral estimator.
The unresolved blocker is a validated prior or independent information that
improves model recovery while meeting the unchanged forward-score gate.
The cases are synthetic draws from known families and a fixed linear operator.
No field or novelty claim follows. Reserved confirmation was never generated.
No threshold was tuned after the pilot.

The [compact receipt](m12-observable-spectral-1.json) binds source hashes,
metrics and full-record hashes to `E:/_Datos/CAOS_Geophysics/m12-observable-spectral-1`.
Two focused tests passed, including zero-threshold parity with the quadratic
solve. Verify the saved aggregates and intervals without generating cases with

```powershell
python -B scripts/verify_m12_observable_spectral.py E:/_Datos/CAOS_Geophysics/m12-observable-spectral-1
```

For reproduction use a new output directory and set `OPENBLAS_NUM_THREADS=1`
and `OMP_NUM_THREADS=1` before running `scripts/run_m12_observable_spectral.py`.
The elapsed time makes the result-file digest run-specific.
