# First-arrival user-data adversarial validation

| requirement | adversarial check | gate |
| --- | --- | --- |
| VUD-01 | Plant duplicate JSON keys, nonfinite constants, excessive depth and size, invalid units, impossible rays, and shape mismatch; require rejection at the bounded physical parser. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_01_rejects_forged_requests` |
| VUD-02 | Compare the accepted result against the exact submitted bytes and ray sequence; refute changed source hashes, reordered identifiers, input mutation, or invented known-truth claims. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_02_preserves_supplied_identity` |
| VUD-03 | Perturb times, uncertainties, and lambda, then plant active velocity bounds; compare the result with an independently assembled SciPy bounded least-squares oracle and require the projected KKT gate. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_03_refutes_unbounded_or_unweighted_solves` |
| VUD-04 | Plant a checkpoint digest mismatch and a changed acquisition path; require identity rejection, actual learned inference on the supplied survey, and retained failure/domain warnings. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_04_rejects_checkpoint_substitution` |
| VUD-05 | Alter result bytes and recompute their outer hash, inject inconsistent residual or KKT values, interrupt producer verification, and reopen a historical v1 record; reject forged v2 success while preserving the legacy status. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_05_rejects_forged_generations` |
| VUD-06 | Plant malformed input and an already occupied output directory; require a nonzero CLI exit, no partial success manifest, and byte-identical existing output. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_06_cli_fails_closed` |
| VUD-07 | Plant duplicate column names, a short row, a mapped column that is absent, or one input field mapped twice; reject before inversion. In the browser, prove a CSV cannot calculate until citation/rights/scope are explicitly selected, then verify a synthetic case retains original-byte and effective-request hashes, returns the physical result and makes zero API requests. | `frontend/src/test/velocity-browser.test.ts::adversarial: rejects ambiguous CSV headers, incomplete rows and duplicate mappings`; `frontend/e2e/velocity-browser-calculator.spec.ts::synthetic CSV requires explicit provenance declarations and runs locally without API traffic` |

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
