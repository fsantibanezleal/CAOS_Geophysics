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

**Sequencing deviation:** an earlier S2-A fold-0 run had passed all eight
epsilon stages at commit `8945368`, but its `magnetic_calibration.py` hash was
`d5bdaae1c9181597540168c925d2b9af1f640b4d8400bb3878173aabb7a8761a`. The
matrices below used the later source at `5d9f761`, whose calibration hash was
`726af9b6e43afdbbdaa81c5de7d7f44c677d6884bbead7721461fbf535978604`; the exact
current-source sparse-fold gate therefore remained open when they started.
These matrices are retained as supplementary diagnostics and do not satisfy
that gate. A source-exact replay at `96a2cc0` subsequently passed all eight
stages and the independent terminal certificates; its receipt is recorded in
the [M04 validation log](../design/features/m04-survey-inversion/validation.md).
No further candidate matrix is needed to close that first-fold gate. The
retained wall-cap failures still require solver analysis before a new matrix is
selected.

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

## Receipt-backed cost profile

`scripts/summarize_m04_candidate_failures.py` reopens the three immutable
matrices, verifies every listed cell-receipt SHA-256, and summarizes the
retained failures without rerunning a fit. It verified all 72 cell receipts and
found 29 sparse `wall_cap` outcomes. The table reports only the time explicitly
recorded inside successful terminal certificates; the remainder is not
assigned to a cause by these receipts.

| Matrix | Sparse wall caps | Completed stages among failures | Median terminal-certificate time | Median share of fit time | Maximum last prospective bytes |
| --- | ---: | --- | ---: | ---: | ---: |
| S2-A, Nov 12 source | 11 | 0:2, 1:2, 2:2, 3:3, 4:2 | 49.033 s | 40.9% | 753,668,624 |
| S2-B, Dec 6 source | 11 | 1:6, 2:3, 3:1, 5:1 | 39.766 s | 33.1% | 753,710,352 |
| S2-D, Dec 6 source | 7 | 1:1, 2:5, 4:1 | 45.670 s | 38.1% | 753,689,488 |

The measured wall-cap fits stopped between 120.015 and 120.063 seconds. Their
last recorded prospective allocations were below the unchanged 805,306,368-byte
limit; one S2-D receipt lacked that final scalar. This points to wall time as
the observed failure mode for these fits, not a memory refusal. Terminal
certificates consume a material part of recorded time, but this evidence does
not show they are the only or largest cost. The next bounded profiling step is
to time exact line-search certification and magnetic-domain checks on one
source-bound fold before changing solver code or selecting another matrix.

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
