# M04 sparse surrogate stationarity and bounded relaxation

The [frozen Newton matrix](m04-newton-calibration-20261230.md) retained twelve
sparse failures. On S2-A beta 100 fold 0, replay of the original solver reached
a coordinate at 3.47e-17 above its zero bound. The exact-bound KKT residual
remained 0.03143 after normalization. Its proposed bound step reduced the
unscaled feasible gradient infinity norm to 1.41e-11. Subtracting full
objectives reported +1.02e-12, although the directional slope was -6.07e-14.

The [stable difference](../../data-pipeline/magnetic_stable_newton.py) evaluates
the same Armijo difference as the gradient linear term plus the exact
nonlinear magnitude remainder, whitened prediction-change norm and quadratic
regularizer curvature. It retains the original box, 1e-8 inner KKT, 250-step
cap, 120-second sparse budget and 805,306,368-byte limit. The
[development bridge](../../data-pipeline/magnetic_stable_sparse.py) also tries
two bounded extrapolations of the IRLS direction, 1.5 and 2.0, selecting a
lower true fixed-epsilon objective when available. The original eight
epsilon stages, 20-update cap, true-gradient limit, relative-change limit and
monotonicity check remain unchanged.

## Development-only results

S2-A request SHA-256
`1cd4856c59b9b3b680ee83be1e024dd4a06cd9c43799028fc3ba055bf6aa7e7a`.
Only beta 100 development fit rows were used. No validation or outer scores
were computed. Receipts are under the external data root in `research-runs`.

| Fold | Result | Terminal true gradient / limit | Receipt SHA-256 |
| --- | --- | --- | --- |
| 0 | Converged, 73 updates | 1.39425e-4 / 2.41948e-4 | `bb447b913111d655b8e35c8b412e6b34e17780ff41b90494a9270707fa3e36cd` |
| 1 | IRLS cap at epsilon 0.0015625 | 5.19594e-4 / 1.48686e-4 | `b1beec0d23a74f74d72770c9307c4cf4ac62bbb6ee1b0e4bdc8f7568a357acae` |
| 2 | IRLS cap at epsilon 0.0015625 | 5.62734e-4 / 1.68467e-4 | `c81408c8cfb2b920f1f2b1be030350954ce9e28e78a8bdd04f044031ecbc556a` |

All recorded true-objective monotonicity checks passed. The candidate remains
ineligible for three-fold selection. The original matrix and its selected L2
model remain unchanged. These results do not establish predictive or field
acceptance.

Run a single development fold with
`python -B scripts/run_m04_stable_sparse.py --help`. The output must be a
new file under the configured external data root. The mathematical controls
compare the difference with the full objective and independently recompute
the box KKT.
