# M12 slowness control blend: bounded pilot

The [preregistered protocol](../design/features/m12-velocity-validation/slowness-control-blend-protocol.md) tested whether blending the single-step and Cauchy8 estimates in slowness space could reduce time error while retaining velocity accuracy. The blend preserves the velocity bounds and is linear under the shared Q operator. This is a conventional ensemble hypothesis. The [published edge-preserving tomography study](https://doi.org/10.1088/1742-2132/9/2/138) motivates the regularization comparison and uses a different forward model.

Development selected alpha 0.2 on 64 cases. The frozen pilot used 48 new joint-shift cases. Each control received identical observations, geometry, bounds and Q. The result is a failed progression gate.

| Method | Mean velocity RMSE [m/s] | Mean noisy Q-time RMSE [ms] |
| --- | ---: | ---: |
| Quadratic | 91.6044 | 2.11306 |
| Single | 57.9778 | 0.92770 |
| Cauchy8 | 50.1146 | 0.95991 |
| TV8 | 54.7238 | 1.01528 |
| Blend | 50.9081 | 0.93744 |

Blend/Cauchy8 ratios were 1.01583 for velocity (95% paired interval 1.00654 to 1.02517) and 0.97659 for time (0.97268 to 0.98064). The blend passed both baseline comparisons but failed the velocity comparison against Cauchy8. No retuning or confirmatory run followed. The reserved seeds remain unopened. This pilot is now exposed and cannot serve as fresh confirmation.

The [machine-readable summary](m12-slowness-control-blend-1.json) records source hashes, development scores, selection, comparisons and full-record digests. The original freeze and per-case result remain in `E:/_Datos/CAOS_Geophysics/m12-slowness-control-blend-1`. Source and freeze hashes, seed range, selection, means, ratios and paired intervals were checked against those records. Three focused tests passed.

To reproduce, use a new external directory and one BLAS thread:

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
python -B scripts/run_m12_slowness_control_blend.py --output E:/_Datos/CAOS_Geophysics/m12-slowness-control-replay
```

The elapsed time makes the result-file digest run-specific. The intervals resample cases within the authored synthetic cohort. The inverse knows Q, and the study excludes bent rays, correlated errors and field measurements. No field, novelty or full R-008 acceptance is established. Prior failed gates remain unchanged.
