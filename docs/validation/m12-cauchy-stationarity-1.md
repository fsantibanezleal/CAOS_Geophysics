# M12 Cauchy stationarity: failed development gate

The [preregistered study](../design/features/m12-velocity-validation/cauchy-stationarity-protocol.md)
tested whether incomplete Cauchy8 optimization contributed to the tradeoff
observed in the [slowness blend pilot](m12-slowness-control-blend-1.md).
The candidate minimizes the same floored Cauchy edge objective using bounded,
objective-checked reweighting. The analytic gradient was checked against a
central difference in the focused tests. The optimizer is local.

## Development result

All 48 fresh development cases reached the declared projected-step tolerance.
No update cap or line-search failure occurred. All arms used the same picks,
geometry, bounds and bilinear Q. Velocity is in m/s and noisy Q-time in ms.

| Method | Velocity RMSE | Noisy Q-time RMSE |
| --- | ---: | ---: |
| Quadratic | 14.064848 | 0.733478 |
| Single | 14.342252 | 0.599642 |
| Cauchy8 | 13.779082 | 0.680052 |
| TV8 | 13.765890 | 0.665890 |
| Safeguarded | 13.781248 | 0.680046 |

Mean objective fell from 1.918142711 to 1.918141588 and mean projected-step
infinity norm fell from 6.99e-6 to 5.90e-8. Safeguarded/Cauchy8 velocity
and noisy-time ratios were 1.00015719 and 0.99999141. The velocity gate
failed despite the lower objective. Clean Q-time RMSE was 0.569900 ms versus
0.569896 ms for Cauchy8. Further optimization did not resolve the tradeoff
on these development cases.

## Identifiability and limits

Each 128 by 256 Q matrix has numerical rank 128 and nullity 128 at the
declared SVD tolerance. Full row rank does not identify the 256-cell model.
Regularization selects among data-equivalent models. These results use known
synthetic families, straight rays and independent Gaussian pick noise. They
do not establish field accuracy or scientific acceptance.

The development gate failed, so neither the pilot nor the reserved confirmation
was generated. No parameters or thresholds were changed after the result.
Previous failures remain valid. The [compact receipt](m12-cauchy-stationarity-1.json)
binds source hashes and aggregate metrics to the full records at
`E:/_Datos/CAOS_Geophysics/m12-cauchy-stationarity-1`.

To verify retained receipts without generating cases, run

```powershell
python -B scripts/verify_m12_cauchy_stationarity.py E:/_Datos/CAOS_Geophysics/m12-cauchy-stationarity-1
```

To reproduce in a new directory, set `OPENBLAS_NUM_THREADS=1` and
`OMP_NUM_THREADS=1`, then run `python -B scripts/run_m12_cauchy_stationarity.py
--output E:/_Datos/CAOS_Geophysics/m12-cauchy-stationarity-replay`.
The run-specific elapsed time changes the result digest.
