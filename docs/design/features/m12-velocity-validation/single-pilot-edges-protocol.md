# M12 single-pilot edge weighting study

## Question and prior evidence

The [split-concordant study](../../../validation/m12-split-concordant-edges-1.md)
found the single full-data pilot better than split concordance on joint
synthetic velocity and time errors. This motivates a fresh test of one-step
edge weighting. The earlier held-out cases are exposed and excluded from
selection and evaluation here. The mechanism may simply be conventional
reweighting. No novelty or field superiority is asserted.

[Daubechies et al.](https://doi.org/10.1002/cpa.20303) analyze IRLS for sparse
recovery under their assumptions. [Jiang and Zhang](https://academic.oup.com/jge/article/15/1/207/5112914)
study modified TV in first-arrival tomography. These results do not prove
convergence or recovery for the clipped, fixed-step procedure here.

## Method and controls

Use the same synthetic 16 by 16, 800 m problem, reference, 128 picks, bilinear
Q, 1 ms independent noise and bounds as the prior study. Define q=1000(s-s0),
B=Q/10 and y=(t-Qs0)/0.01. The baseline solves
||Bq-y||² + lambda ||Dq||² + 0.01||q||², then clips slowness to
[1/4000,1/1400]. D is the horizontal and vertical difference operator.
Select lambda from 1,10,100,1000 on development mean per-case velocity RMSE.
All arms share this lambda and the identical observations, geometry and bounds.

The candidate computes the clipped baseline pilot, sets
w=max(0.15,1/(1+(Dq/tau)²)), and solves the weighted quadratic once using
D.T diag(w) D, with identical final clipping. q for each weight update is
reconstructed from clipped slowness. Compare against eight fixed updates of
the same Cauchy weights, eight fixed updates of smooth-TV weights
max(0.15,1/sqrt(1+(Dq/tau)²)), and a fixed permutation of candidate weights.
The iterative arms start at the same clipped baseline and clip after each
solve. They are bounded-iteration controls, with no convergence guarantee.
The permutation uses PCG64 seed 130712. A full-data pilot can reinforce
noise or erase genuine edges. Controls test whether location and iteration
explain the effect.

Select tau independently for each nonpermuted adaptive arm from
0.0125,0.025,0.05,0.1,infinity on development only. Infinity means the
baseline. Among choices strictly improving both mean errors, minimize the
mean of the two baseline ratios, breaking ties toward larger tau. If none
qualify, use infinity. The permutation uses the candidate's selected tau.
No held-out selection or parameter revisions are permitted.

## Partitions and decision

Development: 160 at seed base 1307001, layered/lens/dipping on A/B.
ID: 160 at 1317001. Family-only: 80 at 1327001, fault/salt on A/B.
Acquisition-only: 80 at 1337001, training families on C. Joint: 160 at
1347001, fault/salt on C. Seed equals base plus index, family cycles first
and layout cycles after a family cycle. Generate and hash development,
then freeze selections and source hashes before creating test cohorts.

Report mean per-case velocity RMSE in m/s and noisy Q-time RMSE in ms,
per-family results, clipping, paired differences and 95% paired-case
percentile bootstrap ratio intervals (20,000 draws, PCG64 seed 61212026).
Original M12 joint criterion requires both mean errors below the matched
baseline. This study additionally requires both interval upper bounds below
one against baseline. A claim for the one-step mechanism over the tested
alternatives requires both upper bounds below one against each independently
selected iterative control as well. Report each gate separately. These
intervals describe resampling of these synthetic cases only.

Use CPU float64, one BLAS thread, no GPU or network training. Record elapsed
time and failures. Dense systems have 256 unknowns and 128 observations;
peak memory is unmeasured unless explicitly sampled. Preserve every prior
negative result and all new failures. No field acceptance, novelty, or
superiority to the wider literature follows from this bounded test.
