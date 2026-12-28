# M12 independent slowness blend v1

## Hypothesis and scope

The frozen learned residual can improve velocity estimates while perturbing
observable times. A scalar blend in slowness space can shrink that perturbation
without changing the model or exceeding velocity bounds. This is a calibration
experiment using known synthetic clean times, not a field procedure or a claim
of novelty. It differs from the box-nullspace projection, which preserves the
straight-ray response exactly. The matched quadrature operator Q is used for
the classical inverse, features, clean generation and evaluation.

## Frozen design

Use the epoch-15 matched-training checkpoint and lambda 100, pinned in the
executable. No network training or historical test access. Generate 64 new
calibration realizations from seeds 2026122700–2026122763 using the existing
layered, lens and dipping families and layouts A/B. Fit one scalar alpha in
[0,1] by least squares on clean Q-time errors. The prediction is the convex
combination of classical and learned slownesses. If the selected alpha fails
to improve mean velocity RMSE on calibration, freeze alpha zero. Record the
unconstrained optimum and the decision. Freeze the scale, source identity and
calibration manifest before generating validation.

Generate 64 ID, 64 family-only, 64 acquisition-only and 128 joint validation
realizations with seed bases 2026122800, 2026122900, 2026123000 and 2026123100.
Use existing fault/salt families for family shift and layout C for acquisition
shift. Keep the existing noise distribution and all cases. Report classical,
frozen learned and blended estimates on identical observations. The primary
joint criterion requires mean velocity and clean-time RMSE ratios below one,
their paired percentile-bootstrap 95% upper bounds below one, and the mean
observed-time RMSE ratio below one. Use 5,000 paired resamples with seed
20261227. Also report all other cohorts and families. Failures remain results.

This is independent realization-level validation within known synthetic
families and layouts. It does not establish field accuracy, independence from
the original model-development family choices, or superiority over all SOTA.
The historical BS-1 results and acceptance thresholds remain unchanged.
