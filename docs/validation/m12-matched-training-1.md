# M12 operator-matched residual training

The frozen CUDA study trained for 40 epochs using the protocol in
`docs/design/features/velocity-physics-refinement/operator-matched-training.md`.
Calibration selected epoch 15 and lambda 100. The baseline and network inputs
use the same bilinear quadrature operator Q used to generate and score times.
The CPU replay reconstructed every held-out record and reproduced its metrics.

| Cohort | Velocity ratio | Oracle-time ratio |
| --- | ---: | ---: |
| ID | 0.889310 | 0.968634 |
| Family only | 0.980306 | 1.002817 |
| Acquisition only | 0.880786 | 0.969806 |
| Joint | 0.978992 | 0.998331 |

The joint point estimates satisfy the declared below-one criterion. The
post hoc paired 95% bootstrap intervals are 0.973388 to 0.983939 for velocity
and 0.983642 to 1.012594 for oracle time. The latter includes one. On the
family-only cohort the oracle ratio exceeds one. These results do not establish
field accuracy, statistical superiority in time prediction, or novelty over
other published methods. Known synthetic families and layouts limit transfer.

The full receipt and checkpoint remain in
`E:\_Training\geophysics-m12-matched-training-1`. Their hashes and the
per-cohort summaries are in `docs/validation/m12-matched-training-1.json`.
Run the following against that directory to replay the frozen evaluation
without retraining, then reproduce the descriptive bootstrap separately.

```text
python scripts/verify_m12_matched_training.py E:\_Training\geophysics-m12-matched-training-1
python scripts/analyze_m12_matched_training.py E:\_Training\geophysics-m12-matched-training-1
```

The verifier checks source and checkpoint hashes, cohort identities, epoch
selection from the saved history, lambda selection and every test metric.
It does not independently reproduce CUDA optimization or authenticate the
training history. The previous negative studies remain unchanged.
