# M12 observable spectral shrinkage: preregistration

The [stationarity experiment](../../../validation/m12-cauchy-stationarity-1.md)
converged without improving velocity over Cauchy8. Q has rank 128 for 256
unknowns. A further optimizer pass cannot resolve this ambiguity. Test a
different hypothesis, that selective shrinkage of noisy observable modes
can improve recovery. This is a conventional spectral experiment, not a
claim of novelty. [Adaptive hard-thresholding for linear inverse problems](https://doi.org/10.1051/ps/2012003)
studies related thresholding under assumptions not established here.
[Donoho and Johnstone](https://doi.org/10.1093/biomet/81.3.425) motivate
the universal noise threshold in an orthonormal setting. Their wavelet
guarantees do not transfer to this inverse problem.

## Frozen estimator

Use the existing 16 by 16 grid, 128 picks, bilinear Q, 1 ms independent
Gaussian noise and velocity bounds. Set q=1000(s-s0), B=Q/10,
y=(t-Qs0)/0.01, and H=0.01 I + 100 D' D, the existing quadratic prior.
Compute W=H^(-1/2) and the thin SVD B W = U diag(d) V'. Retain singular
values above max(shape)*eps*d_max. For each retained mode set
e=U' y and e*=sign(e) max(|e|-0.1 sqrt(2 log r),0), where r is rank.
Return q=W V diag(d/(1+d²)) e*, then apply the existing slowness bounds.
The threshold follows from the known noise scale in y and is fixed before
evaluation. The zero-threshold expression equals the quadratic inverse
before clipping. Shrinkage changes the observable fit and leaves the
prior-whitened null component at zero before clipping. It can bias strong
signals and worsen noisy-time fit. No threshold or rank is selected by truth.

## Fixed independent evaluation

Evaluate 48 development realizations at seeds 1707001..1707048, training
families and layouts A/B. Independently evaluate 48 pilot realizations at
1717001..1717048, fault/salt and layout C, regardless of development results.
The two cohorts and estimator are fixed before either is generated. Reserve
1727001..1727128 for confirmation and do not generate them. These are fresh
synthetic draws, not independent surveys or unseen geological families.

Compare the quadratic, single, Cauchy8, TV8 and spectral estimators on
identical observations, bounds and Q. Report velocity and noisy Q-time
RMSE, clean Q-time as a diagnostic, clipping, rank, retained coefficient
counts and pre-clipping row/null errors in whitened coordinates. The pilot
requires both mean ratios and paired 95% interval upper bounds below one
against both quadratic and Cauchy8. Use 20,000 case-bootstrap draws with
seed 61212026. Report all other controls without selection. Preserve any
failure and stop without retuning or opening confirmation. This test cannot
establish field performance or resolve nullspace ambiguity.
