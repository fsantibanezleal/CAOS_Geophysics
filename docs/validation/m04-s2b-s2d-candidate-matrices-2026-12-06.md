# M04 S2-B and S2-D candidate matrices — 2026-12-06

## Purpose and boundary

Two additional authored synthetic controls were run to determine whether the
frozen M04 selection procedure could produce a receipt-backed sparse-selected
result for bundle testing. Both experiments used the current product source at
`5d9f761` (`docs(m04): align method requirements with SDD gate`), the frozen
16-candidate/three-fold matrix, the existing `120 s` per-fit cap, and the
existing CPU solver path. No beta, penalty, epsilon, fold, wall cap, data row,
or outcome was changed or retried. Receipts were written outside the checkout
under `$GEOPHYSICS_LOCAL_DATA_ROOT/research-runs/`.

**Sequencing deviation:** the existing M04 validation record requires the
first S2-A sparse fold to pass all eight epsilon stages and its independent
certificate before any additional candidate matrix is run. That gate was still
open when these S2-B and S2-D matrices were started. They are retained as
supplementary diagnostic evidence only; this ordering deviation does not
advance or satisfy the prescribed M04 gate. No further candidate matrix is to
be run until the S2-A sparse-fold gate passes.

These are synthetic controls, not field observations. Candidate-matrix
completion does not include final refit, sealed outer evaluation, bundle
export, field validation, method acceptance, or online admission.

## Immutable run identities

| Control | Request SHA-256 | Matrix SHA-256 | Selection | Complete candidates |
| --- | --- | --- | --- | --- |
| S2-B, linear TMI | `0ffaaf2dad75ae2aed69441496b93b0517c0cde552c50b44a758627ac963dddc` | `e7609e52d5e1d92093d2c8f3d89e62c7a63ff404a51c9e16807a1285480580d7` | `beta-1000-l2` | 6 / 16 |
| S2-D, linear TMI | `91420eefab423c4c9a54ba009a23b04f39fc9a7469c9a9e6bc52db94cc215d2d` | `ee2ae343e4ea9049c1e95fb014dbc236f7473989c429a6535ccb4e2a88b9d37a` | `beta-1000-l2` | 2 / 16 |

Each matrix references 24 beta/fold cell receipts. All 24 file hashes matched
the matrix manifest for each run. Runtime receipts identify Python 3.12.10,
NumPy 2.2.6, SciPy 1.15.2, SimPEG 0.25.2, and discretize 0.12.0.

## Selection evidence

For S2-B, the eligible sparse candidates at beta `0.001` and `0.01` scored
`26517.18805664613` and `26470.46226584318`. Their matched L2 candidates scored
`26516.6958023366` and `26465.709319772297`. The beta `0.1` L2 candidate scored
`26089.826603843638`; the selected beta `1000` L2 candidate scored
`2762.3280661973636`. Sparse candidates at beta `0.1`, `1`, `10`, `100`, and
`1000` were incomplete; the manifest retains their failures.

For S2-D, only beta `100` and `1000` L2 candidates were complete, with scores
`114051.14463211874` and `96000.26399305648`. The selected beta `1000` result
is still an induced-only inverse applied to a deliberately remanent truth
control. It does not validate remanence handling or geology. No sparse candidate
was complete in this matrix.

The bounded fit-failure reasons recorded across the cell receipts include:

| Control | L2 `resource_cap` | Sparse same-fold start refused | Sparse `wall_cap` |
| --- | ---: | ---: | ---: |
| S2-B | 4 | 4 | 11 |
| S2-D | 12 | 12 | 7 |

No solver failure was retried. The S2-D remanence case has broad resource-cap
failures and is a negative control, not evidence for adapting the method to
remanence.

## Interpretation

Neither matrix supplies a sparse-selected final-refit receipt. The bundle issue
remains open. The results show that the current fixed sparse schedule frequently
fails its 120-second fit cap on these controls and that the complete candidates
selected by cross-validation were L2. They do not establish sparse-method
inferiority in general, whole-method acceptance, field performance, or a
validated geological model. The immutable output directories are:

- `$GEOPHYSICS_LOCAL_DATA_ROOT/research-runs/m04-s2b-linear-tmi-20261206`
- `$GEOPHYSICS_LOCAL_DATA_ROOT/research-runs/m04-s2d-linear-tmi-20261206`

The next scientific action is to diagnose the sparse inner-stage wall-cap
failures from these retained histories and compare algorithmic/resource
alternatives under the existing frozen acceptance rules before selecting any
new experiment.
