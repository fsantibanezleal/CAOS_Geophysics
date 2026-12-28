# M12 box projection, synthetic study 1

The box-feasible nullspace projection was evaluated with the existing verified
v3.1 checkpoint and the same regularized straight-ray comparator. Calibration
selected lambda 100 and alpha 1. The study froze these values before evaluating
the four new cohorts. The test contains 160 ID, 80 family-only, 80
acquisition-only and 160 joint-shift realizations. Seeds and exact source hashes
are recorded in the external intent and freeze receipts.

| Joint-shift metric | Bounded | Classical | Ratio |
| --- | ---: | ---: | ---: |
| Velocity RMSE, m/s | 93.0419573 | 95.9960590 | 0.96922684 |
| Independent oracle time RMSE, ms | 2.34190239 | 2.35106370 | 0.99610333 |

The two predeclared ratios are below one. The clip-after-projection comparator
has the same joint scores on this cohort. This experiment therefore does not
establish an advantage over that comparator. The box constraint is useful when
clipping would otherwise change the ray prediction, as shown by the independent
small quadratic-program test. The joint cohort's maximum ray change was
5.94e-18 s. The operator is straight-ray and synthetic families are known.
There is no field validation or claim of general scientific novelty.

A post hoc paired percentile bootstrap over the 160 joint realizations, using
10,000 resamples and seed 87123, gives a velocity-ratio 95% interval of
0.96579062 to 0.97270781 and an oracle-time interval of 0.99460806 to
0.99759734. It excludes training uncertainty. Reproduce it with
`python scripts/analyze_m12_box_projection.py <study-directory>/result.json`.

The external `research-runs/m12-box-projection-1` directory contains
`intent.json`, `freeze.json` and `result.json`. Their SHA-256 values are
`961433164d08f5a68b8711e69769010aee5f9b4980d841ba12bb9db420f6ef2b`,
`4ee108e0f0cf3f8bb3fe1761e66c801b5ff4f0ebfb702d9363cd2b8d14e0f161` and
`9fdc2071361e4478f25145fa843913bc8b9f52ac5f91da56d9b78a465e163449`.
The CPU verifier regenerates all cohorts and compares every metric and record:

```text
python scripts/verify_m12_bounded_projection.py <study-directory> <v3.1-source-run>
```

This is a bounded synthetic result and does not qualify the full product release.
