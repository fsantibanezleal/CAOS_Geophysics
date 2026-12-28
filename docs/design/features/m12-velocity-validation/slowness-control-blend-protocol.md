# M12 slowness control blend: preregistration

## Question

The exposed single-pilot study found lower time error but higher velocity error than Cauchy8. Test whether a convex blend of their slowness estimates retains the Cauchy velocity advantage while reducing time error. This is a conventional ensemble hypothesis, not a claim of novelty. The linear quadrature operator Q makes the blended prediction the same convex combination of predictions. Velocity is nonlinear in slowness, so improvement in both metrics is not guaranteed.

The physical motivation and limitations of edge regularization are discussed by [Edge-preserving seismic imaging using the total variation method](https://doi.org/10.1088/1742-2132/9/2/138). This experiment uses the existing travel-time Q model, not the paper's Born operator. Prior exposed studies are evidence for the hypothesis only.

## Frozen design

Use the existing 16 by 16 grid, 128 picks, Q, independent 1 ms noise, velocity bounds and float64 CPU implementation. Fix lambda 100, single tau 0.0125, Cauchy8 tau 0.05 and TV8 tau 0.025 from the prior development study. Every arm receives identical picks, geometry and bounds. Include clipped quadratic, single, Cauchy8 and TV8 controls. No model training or new noise assumptions. Define s = (1-alpha)/v_cauchy + alpha/v_single and return 1/s. Evaluate alpha in 0, 0.1, ..., 1 on 64 development cases, seeds 1507001 through 1507064, training families on layouts A/B. Choose the positive alpha with lowest mean noisy Q-time RMSE among those with mean velocity RMSE no greater than Cauchy8 and time RMSE strictly lower. Break ties toward smaller alpha. If none qualifies, freeze zero and stop before opening the pilot. Selection uses synthetic development truth only.

If a positive alpha qualifies, write an exclusive freeze receipt with source hashes, versions, development manifest and selection before generating 48 joint-shift pilot cases, seeds 1517001 through 1517048, test families on layout C. Report all cases, means, clipping, paired ratios and 95% paired percentile bootstrap intervals using 20,000 draws and seed 61212026. Compare with all four controls. Pilot progression requires both mean ratios and both interval upper bounds below one against the quadratic and Cauchy8 controls. Record failures without retuning. The pilot is then exposed and cannot be called fresh confirmation.

Only if the pilot passes, reserve a separate confirmatory cohort at seeds 1527001 through 1527128, with the same joint-shift construction and gates. Do not generate it in this bounded pilot. Prior studies' holdouts and the pilot cannot be reused as fresh acceptance. Known synthetic families and a matched linear operator limit transfer. No field, full R-008 or novelty acceptance follows. Preserve the historical gates and negative results.
