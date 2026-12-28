# First-arrival user-data adversarial validation

| requirement | adversarial check | gate |
| --- | --- | --- |
| VUD-01 | Plant duplicate JSON keys, nonfinite constants, excessive depth and size, invalid units, impossible rays, and shape mismatch; require rejection at the bounded physical parser. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_01_rejects_forged_requests` |
| VUD-02 | Compare the accepted result against the exact submitted bytes and ray sequence; refute changed source hashes, reordered identifiers, input mutation, or invented known-truth claims. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_02_preserves_supplied_identity` |
| VUD-03 | Perturb times, uncertainties, and lambda, then plant active velocity bounds; compare the result with an independently assembled SciPy bounded least-squares oracle and require the projected KKT gate. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_03_refutes_unbounded_or_unweighted_solves` |
| VUD-04 | Plant a checkpoint digest mismatch and a changed acquisition path; require identity rejection, actual learned inference on the supplied survey, and retained failure/domain warnings. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_04_rejects_checkpoint_substitution` |
| VUD-05 | Alter result bytes and recompute their outer hash, inject inconsistent residual or KKT values, interrupt producer verification, and reopen a historical v1 record; reject forged v2 success while preserving the legacy status. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_05_rejects_forged_generations` |
| VUD-06 | Plant malformed input and an already occupied output directory; require a nonzero CLI exit, no partial success manifest, and byte-identical existing output. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_06_cli_fails_closed` |
| VUD-07 | Plant duplicate column names, a short row, a mapped column that is absent, or one input field mapped twice; reject before inversion. In the browser, prove a CSV cannot calculate until citation/rights/scope are explicitly selected, then verify a synthetic case retains original-byte and effective-request hashes, returns the physical result and makes zero API requests. | `frontend/src/test/velocity-browser.test.ts::adversarial: rejects ambiguous CSV headers, incomplete rows and duplicate mappings` |
| VUD-13 | Vary regularization on identical picks and verify independent fits and roughness. | `frontend/src/test/velocity-tradeoff.test.ts::adversarial: uses independent solves with the same picks and exposes the data-fit/roughness tradeoff` |
| VUD-12 | Alter stored numerical fields and claims, then require replay rejection. | `frontend/src/test/velocity-browser-replay.test.ts::adversarial: replays all numerical fields and rejects changes to the model or claims` |
| VUD-11 | Propagate declared independent time errors and check the conditional standard deviation. | `frontend/src/test/velocity-resolution.test.ts::adversarial: propagates independent time noise through the fixed-face estimator` |
| VUD-10 | Run the pinned browser model and verify its separate comparator and projected outputs. | `frontend/e2e/velocity-browser-calculator.spec.ts::adversarial: v3.1 runs its pinned model, comparator and projection entirely in the browser` |
| VUD-09 | Perturb observations on the fixed free face and compare the response column. | `frontend/src/test/velocity-resolution.test.ts::adversarial: matches a finite perturbation of the forward data on the same free face` |
| VUD-08 | Plant dependent rays and active bounds; compare projected corrections with independent quadratic controls. | `frontend/src/test/velocity-bounded-projection.test.ts::adversarial: matches independently solved SciPy constrained quadratic controls` |

## Browser CSV evidence, 2026-12-06

The focused browser journey passed on the rebuilt local production bundle:
`npx playwright test -c playwright.velocity-calculator.config.ts -g 'synthetic CSV requires explicit provenance declarations and runs locally without API traffic'`.
Result: 1 passed, 0 skipped, 0 unexpected, 5.32 s wall time; test body 1.519 s.
It first attempted calculation without source declarations and observed the
fail-closed citation/rights/scope message, then declared `owner-permitted` and
`synthetic-control`, ran the authored 128-ray input locally, checked its
physical KKT gate, confirmed both the original CSV SHA-256 and normalized
request SHA-256, and observed zero `/api/` requests. JSON report:
`E:\_Datos\CAOS_Geophysics\validation\m09-csv-20261205\run-03\report.json`,
SHA-256 `b38eeb6e92815ab1e8e93f1dbcec203fd5af0ab36b6e1c98bf3c2c1d83b18b2f`.

This validates the bounded M09 browser intake path only. It does not qualify
field truth, broader survey coordinate transformations, server ingestion or
the overall product release.

## Browser box/null-space projection

VUD-08 uses the actual pinned physics-v2 browser CNN and the classical
solution for the submitted rays. Pivoted reorthogonalization constructs the
ray row space. Dykstra iteration projects the proposed slowness correction
onto the intersection of the ray null space and the physical slowness box.
The implementation checks both iterate change and distance to the null space
at 1e-12 s/m, then checks the original ray operator. Failure stops the
calculation. The export includes the projected field, predictions, residuals,
rank, nullity, iteration count and measured ray change.

The analytic two-cell, dependent-row, bound and invalid-input controls run in
`frontend/src/test/velocity-bounded-projection.test.ts`. The focused desktop
and phone Playwright journey runs the real ONNX model and checks the exported
ray predictions against the classical result. This browser combination uses
physics-v2 and alpha 1. It has not been qualified by the separate offline
v3.1 study and makes no field accuracy claim.
