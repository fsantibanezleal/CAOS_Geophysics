# Operator-matched M12 comparison

The preceding studies generate and score picks with bilinear quadrature Q,
while their classical inverse uses cell-ray A. To test sensitivity to that
discrepancy, the new synthetic control uses Q for the classical inverse and
the nullspace constraint. The existing learned checkpoint remains unchanged.
Both methods receive identical observations, geometry, bounds and selected
regularization. Q is known by construction in this synthetic control.

The new seed bases are 717001, 727001, 737001, 747001 and 757001 for
calibration, ID, family, acquisition and joint cohorts. Counts and families
match the previous protocol. Select lambda and alpha on calibration only, using
the same fixed grids and joint criteria. Freeze them before test generation.
Both joint ratios must be below one to support the bounded hypothesis. Retain
negative outcomes and the prior operator-mismatched experiments. This control
does not establish field applicability or novelty.
