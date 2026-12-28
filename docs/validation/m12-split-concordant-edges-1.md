# Split-concordant edge regularization: bounded synthetic result

The [preregistered protocol](../design/features/m12-velocity-validation/split-concordant-edges-protocol.md)
was committed before implementation and evaluation. The method reduces
quadratic smoothing at edges supported by both interleaved ray subsets.
It uses no truth or family labels at inference. Its relationship to published
edge-preserving tomography is documented in the protocol. No novelty or field
accuracy is established.

## Frozen outcome

Development selected lambda 100 and tau 0.025. The 480 fresh held-out
realizations were evaluated after the selection freeze. Ratios below one
favor the indicated method over the identical clipped quadratic baseline.
Time errors are noisy, matched bilinear Q-time errors, not an independent
physical forward validation.

| Cohort | n | Concordant velocity | Concordant time | Single-pilot velocity | Single-pilot time |
| --- | ---: | ---: | ---: | ---: | ---: |
| ID | 160 | 0.973058 | 0.896895 | 0.977659 | 0.878240 |
| Family | 80 | 0.680050 | 0.509287 | 0.632594 | 0.464824 |
| Acquisition | 80 | 0.978788 | 0.907626 | 0.982737 | 0.889067 |
| Joint | 160 | 0.666747 | 0.507044 | 0.620454 | 0.464483 |

Joint concordant mean errors were 60.6110 m/s and 1.04980 ms. The paired
bootstrap 95% ratio intervals against the baseline were 0.641221 to 0.689360
and 0.494034 to 0.520020. Both satisfy the preregistered baseline gate.
The joint mean clipping fraction was zero. The permuted-weight control
ratios were 0.992498 and 0.949654.

The single-pilot control performed better on both joint metrics. In a
post hoc paired comparison, concordant/single ratios were 1.074611
(95% interval 1.066585 to 1.082781) and 1.091631 (1.080699 to 1.102895).
The baseline gate therefore does not establish a benefit from split
concordance. The single-pilot control is a serious competing explanation
for the gain. These intervals describe case resampling within the authored
cohorts. They do not measure field or training-population uncertainty.
Scientific acceptance remains false.

## Custody and replay

The original external run contains the full per-case records and freeze.
The [machine-readable summary](m12-split-concordant-edges-1.json) retains
the selection, source hashes, cohort manifests, metrics and control comparisons.
The freeze SHA-256 is
`e5ad88f814fa6f8e07d16ca8ccf508365a4fc82f6150f412ff20f925f9775631`.
The result SHA-256 is
`9b0a88076c00f0a306d8610e92ad609bc8a0bfb78287cb47772c8c3abe7e71f8`.
The run took 3.60 seconds on the local CPU with one BLAS thread. Peak memory
was not measured.

Use a new external directory to reproduce the study. The verifier checks
source and split identity, development selection, all held-out records using
an independent dense solve, and summary metrics. Wall time makes a newly
generated result file hash differ from the original.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
python -B scripts/run_m12_split_concordant_edges.py --output <new-external-directory>
python -B scripts/verify_m12_split_concordant_edges.py --study <run-directory>
python -B scripts/report_m12_split_concordant_edges.py --study <run-directory>
```

The prior residual-v3.1 failure and operator-matched nullspace result remain
unchanged. The present experiment does not compare all published alternatives,
test bent rays or correlated pick noise, or establish field performance.
Any further mechanism selection needs a new preregistered split. The held-out
cases here are now exposed and cannot serve as a fresh acceptance set.
