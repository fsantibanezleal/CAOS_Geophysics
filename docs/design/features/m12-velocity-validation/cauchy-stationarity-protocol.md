# M12 safeguarded Cauchy stationarity: preregistration

The exposed slowness blend pilot missed the velocity gate against Cauchy8
(ratio 1.01583) while improving noisy Q-time (0.97659). Cauchy8 was stopped
after eight updates without a stationarity test. The next hypothesis is that
incomplete optimization of its existing edge penalty contributes to the
tradeoff. Lower objective is not evidence of better recovery. No new
geological prior, novelty or field claim is proposed.

Use the existing 16 x 16, 128-pick bilinear Q, 1 ms independent noise,
physical bounds, lambda 100, Cauchy tau 0.05 and weight floor 0.15.
For q=1000(s-s0), B=Q/10 and y=(t-Qs0)/0.01, minimize
0.5||Bq-y||² + 0.005||q||² + lambda sum rho(Dq). Define
rho'(g)=g max(0.15, 1/(1+(g/tau)^2)), rho(0)=0. Integrate the
unfloored expression to |g|=tau sqrt(1/0.15-1), then extend with the
quadratic floor. The penalty is nonconvex in general. Use the clipped
quadratic initialization, at most 40 reweighted updates, and at most 12
backtracks per update. Accept only feasible objective-decreasing steps;
use a projected diagonal-gradient direction if the clipped quadratic
direction cannot descend. Stop at projected diagonal-gradient infinity
norm <= 1e-7 in q units. Report cap and line-search failures explicitly.
No global optimum is asserted.

Generate 48 development cases at 1607001..1607048 (training families,
layouts A/B), then at most 48 pilot cases at 1617001..1617048 (fault/salt,
layout C). Reserve 128 untouched confirmation cases at 1627001..1627128
with the same joint shift. Seeds from earlier studies are not reused.
Run single-threaded float64 on CPU. Compare clipped quadratic, single
step, Cauchy8, TV8 and the safeguarded solve on identical observations.
Report velocity and noisy Q-time RMSE, objective and projected stationarity,
clipping/bounds, and singular values, numerical rank and nullity of Q.
Rank uses the standard max(shape)*eps*smax tolerance and does not establish
geological identifiability. Report clean Q-time error as a diagnostic only.

Proceed to the pilot only if development has a lower mean objective than
Cauchy8 and both mean RMSEs are strictly lower than Cauchy8 and quadratic.
The pilot progression gate requires both mean ratios and both 95% paired
case-bootstrap interval upper bounds below one against both Cauchy8 and
quadratic, using 20,000 resamples and seed 61212026. Other controls are
reported. Freeze source hashes and development manifest before opening
the pilot. Never generate confirmation in this study. Failed gates end
progression without retuning. Known synthetic families and a matched linear
operator limit inference. Preserve all earlier negative receipts.
