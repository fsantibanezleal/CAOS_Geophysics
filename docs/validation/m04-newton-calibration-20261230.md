# M04 Newton exact-total development calibration

The [Newton calibration](../../data-pipeline/magnetic_exact_calibration.py)
integrates the safeguarded exact-curvature solver into L2 and fixed-epsilon
sparse surrogate fits. Sparse starts from the converged same-fold, same-beta
L2 model. The original epsilon schedule, 20-update cap, monotonicity check,
gradient limit and model-change limit remain in force. Each fit retains the
120-second and 805,306,368-byte limits and the 250-step inner cap.

The [matrix runner](../../data-pipeline/magnetic_newton_matrix.py) runs
the eight frozen betas and three development fit partitions sequentially.
It scores only the prescribed development validation rows and selects only
candidates with three converged folds. The existing tie rule is unchanged.
The [freeze](../../data-pipeline/magnetic_newton_freeze.py) independently
replays selection and verifies source, cell, partition and model identities.

## Results

S2-A authored exact-total request SHA-256
`1cd4856c59b9b3b680ee83be1e024dd4a06cd9c43799028fc3ba055bf6aa7e7a`.
The run used one BLAS/OpenMP thread. The external data-root directory is
`research-runs/m04-newton-s2a-20261230` under
`E:/_Datos/CAOS_Geophysics`. It retains all 24 cell receipts, the matrix and
the final refit. Original failed receipts remain untouched.

All 24 L2 fits converged. Twelve sparse fits converged and twelve failed
with `inner_line_search_failed`. Eleven of sixteen candidates completed
all three folds. Failed sparse candidates were excluded from selection.
The selected candidate was `beta-1000-l2` with mean standardized
development quadratic score 1108.4461182. Its development-only refit
converged in three steps with normalized KKT 2.0669e-16.

| Artifact | SHA-256 |
| --- | --- |
| `matrix.json` | `04679eadc684c1a7414cbf21ac2ee7328cc4e4987bbe9141f01a1ba39ef0a980` |
| `final-refit-beta-1000-l2.json` | `a1334fc1d98f611453a907771ae8b6fd6a8a85c56fb8288f9a79872e965d2b03` |
| Frozen model, float64 little-endian | `5618fa3e8fb4132e70f0a27ef0ec6677b19115870e5cd061f7f7772892406ee9` |

The S2-A request already has a consumed outer intent and result. No outer
observations were read or evaluated in this run. The new development freeze
cannot establish independent predictive improvement. The existing outer
receipt remains associated with its original model. Field acceptance and
production admission remain unverified.

## Reproduction

The [CLI](../../scripts/run_m04_newton_calibration.py) supports one frozen
cell via `--cell BETA_INDEX FOLD`, resumable sequential execution via
`--run`, aggregation via `--aggregate`, and a single selected refit via
`--freeze`. Use a new external directory for a new development run.
Resuming requires matching source and request identities. The freeze refuses
to overwrite a prior receipt. No outer evaluation command is exposed here.
