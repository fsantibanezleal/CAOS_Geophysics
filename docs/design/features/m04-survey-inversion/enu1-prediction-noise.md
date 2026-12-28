# ENU1 fixed-face prediction noise diagnostic

The development comparison found substantial validation error after vertical
refinement. The existing M04 fixed-face noise operator can quantify one
contribution using the training and validation geometry and the saved models.

For each retained model, freeze the free variables strictly inside the
original bounds. Let A be the training Jacobian divided by the declared
noise SD, P the validation Jacobian in nT per q, and Q the volume and face
penalty quadratic. The local response to unit whitened training noise is
`P_F (A_F^T A_F + beta Q_FF)^(-1) A_F^T`. The existing
`fixed_face_noise_gain` implementation computes its row variances and
effective degrees of freedom with Cholesky solves.

Use the pinned ENU1 request and the two saved models. The runner reads
geometry and model values only. The bounded parser scans the request tokens
including outer tokens. It does not materialize observation values or score
any partition. No fitting, beta selection or model change occurs.

This diagnostic holds the active face, beta and reference fixed. It excludes
model bias, future measurement noise and changes in the active set. It cannot
establish predictive acceptance or calibrated confidence intervals.
