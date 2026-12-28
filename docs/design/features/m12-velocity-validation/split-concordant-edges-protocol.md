# M12 split-concordant edge regularization

## Preregistered question

Can agreement between two independently noisy, interleaved ray subsets identify
persistent model edges and improve both velocity and time prediction on fresh
joint-shift synthetic cases? This is a proposed mechanism. Its novelty and
superiority are unestablished. The residual-v3.1 failure and operator-matched
nullspace time ratio of 1.0 remain frozen. The latter preserves the data
response and cannot generally improve it. The new method instead changes the
regularization of the data-informed inverse.

## Basis and assumptions

Jiang and Zhang, [modified total variation tomography](https://academic.oup.com/jge/article/15/1/207/5112914),
show an edge-preserving alternative to quadratic smoothing. [Double-difference
edge regularization](https://academic.oup.com/gji/article/201/2/574/574878)
uses prior interfaces. Neither establishes the efficacy of this split-based
weighting. The [resolution analysis](https://link.springer.com/article/10.1007/s00024-022-03211-9)
explains why good data fit need not resolve the model. The proposed weighting
assumes independent pick noise across interleaved ray rows and sufficient
coverage in both halves. Correlated noise, opposing pilot gradients and
unobserved edges can invalidate the mechanism. It cannot recover unresolved
structure uniquely. Straight rays and the known synthetic operator omit
refraction and field errors.

## Algorithm and comparison

Use the existing 16 by 16, 800 m domain, reference, families and layouts.
The same bilinear operator Q generates picks and defines the inverse for all
arms. Define q=1000(s-s0), B=Q/10, y=(t-Qs0)/0.01. The clipped baseline solves
||Bq-y||² + lambda ||Dq||² + 0.01||q||², then clips slowness to
[1/4000,1/1400]. D contains horizontal and vertical forward differences.
Choose lambda from 1,10,100,1000 by minimum mean per-case development velocity
RMSE, with smaller lambda breaking ties. All arms use that same lambda.

Fit two clipped pilot inverses on alternating receiver rows within both ray
orientations. Scale each pilot data term by sqrt(2) to preserve its expected
weight. For each edge take the smaller absolute pilot gradient when signs
agree, and zero otherwise. Set w=max(0.15,1/(1+(g/tau)^2)). Solve the full
quadratic with D.T diag(w) D, and apply the identical physical clipping.
The weights are fixed before the final solve. Select tau from 0.025, 0.05,
0.1 and infinity on development only. Infinity is exactly the baseline.
Among candidates with both mean velocity and noisy Q-time RMSE strictly below
baseline, minimize the mean of their two ratios, breaking ties toward larger
tau. If none qualify, select infinity. Compare a single full-data pilot
weighting and a fixed permutation of concordant weights at the selected tau.
These controls receive identical picks, bounds and regularization. No labels,
family or layout enter the estimator.

## Frozen partitions and acceptance

Development: 160 cases, seed base 1207001, training families on A/B.
ID: 160 at 1217001. Family only: 80 at 1227001, fault/salt on A/B.
Acquisition only: 80 at 1237001, training families on C. Joint: 160 at
1247001, fault/salt on C. Seed is base plus index, family cycles first,
layout cycles after each complete family cycle. These namespaces are separate
from the prior M12 studies. No held-out scoring may influence selection.
Freeze the selected parameters, source hashes and development manifest before
generating the held-out cohorts. Use NumPy PCG64 and 1 ms independent Gaussian
noise. No new network training or GPU is required.

Report mean per-case velocity RMSE in m/s and noisy Q-time RMSE in ms for
every arm and cohort, paired differences and 95% percentile paired-case
bootstrap ratio intervals (20,000 draws, seed 61212026). Report per-family
results, clipping, failures and runtime. The joint hypothesis survives only
if both ratio upper bounds are below one. This is a synthetic comparison
against matched clipped quadratic inversion, with no claim of field
acceptance, independent operator validation or superiority to all methods.
Keep all negative results and all previous sealed cohorts unchanged.

## Implementation and resources

Use float64 NumPy and SciPy Cholesky for 256 unknowns and 128 picks.
Cache the fixed pilot factors by layout; solve the per-case weighted systems
on CPU. Dense matrices are appropriate at this fixed scale and are not a
scalable field implementation. Sparse solvers and matrix-free iterative
methods may be preferable at larger grids but require separate conditioning
and convergence tests. GPU transfers and JIT compilation are unnecessary for
this bounded study; no speed superiority is claimed. Record wall time and
thread settings. Use one BLAS thread, no parallel jobs and external output
under the configured data root. Record missing resource measurements.
