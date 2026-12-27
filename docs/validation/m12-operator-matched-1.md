# M12 operator-matched synthetic control

The frozen operator-matched study uses the same bilinear quadrature matrix for
the classical inverse, nullspace constraint and oracle score. Lambda 100 and
alpha 1 were selected on calibration. The CPU replay verifies all four fresh
test cohorts, their records, source hashes and metrics.

On the 160 joint realizations the velocity RMSE was 88.43047 m/s for the
correction and 90.39286 m/s for the classical baseline, ratio 0.97829044.
The oracle-time RMSE was 2.05635961 ms for both, ratio 1.0. The correction
preserves the matched linear data response. The predeclared requirement that
both ratios be strictly below one therefore failed. The earlier unmatched
study cannot establish improved predictive fit under the matched operator.

The external `research-runs/m12-matched-1` intent, freeze and result files have
SHA-256 `aa6cc53cf5053f1a921005e83b14008d18dd7acbc40c0c2b6502890636760a2d`,
`5732520383d0b6d5823226a74197399f2ae7c48fe690b4c359149374e372152d` and
`a1e8ff72239e4b9f14f8a339935c9d3591ed4e3fe3096f79660bd97a28bafa6f`.
Run `python scripts/verify_m12_operator_matched.py <study-directory> <v3.1-source-run>`
to reproduce the comparison. The study is synthetic and uses a known operator.
