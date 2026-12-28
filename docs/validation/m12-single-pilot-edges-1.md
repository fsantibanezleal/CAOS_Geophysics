# Single-pilot edge weighting: fresh synthetic evaluation

The [preregistered protocol](../design/features/m12-velocity-validation/single-pilot-edges-protocol.md)
tests the single-pilot control that outperformed split concordance in the
[previous study](m12-split-concordant-edges-1.md). The candidate is one
weighted quadratic solve after a clipped baseline pilot. The controls use
eight Cauchy or smooth-TV reweighting steps and permuted candidate weights.
The iterative controls are fixed-step algorithms and have no convergence
guarantee. Each adaptive arm selected its own scale on development only.
The frozen lambda was 100. Scales were 0.0125 for single, 0.05 for Cauchy
and 0.025 for TV. The single scale is at the lower edge of the tested grid.

## Held-out results

Ratios below one favor the method over the same clipped quadratic baseline.
The time metric is noisy matched-Q travel-time RMSE, in ms.

| Cohort | n | Single velocity | Single time | Cauchy8 velocity | Cauchy8 time | TV8 velocity | TV8 time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ID | 160 | 1.007182 | 0.822293 | 0.979671 | 0.927499 | 0.975898 | 0.909129 |
| Family | 80 | 0.631591 | 0.447446 | 0.536639 | 0.461285 | 0.593288 | 0.488791 |
| Acquisition | 80 | 0.992749 | 0.819793 | 0.978901 | 0.928018 | 0.974041 | 0.908667 |
| Joint | 160 | 0.623262 | 0.442485 | 0.530096 | 0.455745 | 0.584934 | 0.483305 |

Joint single-pilot mean errors were 56.6550 m/s and 0.922565 ms. Its
95% paired bootstrap ratio intervals against baseline were 0.605822 to
0.639262 and 0.437187 to 0.447842. Both original mean and additional
baseline interval gates passed. The permuted control ratios were 0.987807
and 0.873489.

Against Cauchy8, single-pilot ratios were 1.175754 for velocity
(1.145676 to 1.208782) and 0.970906 for time (0.956360 to 0.985889).
Against TV8 they were 1.065525 (1.050549 to 1.081623) and 0.915541
(0.904162 to 0.927099). The preregistered joint mechanism gate failed.
The one-step method trades velocity accuracy for lower time residual in
these cohorts. Its ID velocity ratio also exceeded one. No general superiority
or new scientific method is established.

## Evidence and limits

The [summary](m12-single-pilot-edges-1.json) binds the source hashes,
development selection, cohort manifests and metrics to the full external
run. Freeze SHA-256 is
`63830064d7e41f193d4d48e8c1efbf624d64b05647298e6daa05425c22bc9d87`.
Result SHA-256 is
`4b11c305d3a1e708f83134623fe2a479aaedf7d8b5ef8141f1074d8945164d7d`.
The CPU run took 14.85 seconds with one BLAS thread. Peak memory was not
measured. The independent dense-difference replay verified all 480 held-out
records and the reported gates. Three focused tests passed.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
python -B scripts/run_m12_single_pilot_edges.py --output <new-external-directory>
python -B scripts/verify_m12_single_pilot_edges.py --study <run-directory>
python -B scripts/report_m12_single_pilot_edges.py --study <run-directory>
```

The full run contains per-case records. A new run has a different result
hash because elapsed time is recorded. The synthetic Q operator is known
to the inverse and scorer. Bootstrap intervals resample cases within these
fixed cohorts. Field errors, correlated picks, bent rays and geological
population uncertainty remain untested. Scientific acceptance remains false.
All previous negative results remain unchanged. These holdouts are now
exposed and cannot select or validate another candidate.
