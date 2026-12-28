# First-arrival user-data tools

This extends the approved local M09/M12 data-tools scope. It does not change the
frozen learned benchmark, train a new checkpoint or assert field accuracy.

| ID | Requirement | Gate |
| --- | --- | --- |
| VUD-01 | WHEN request bytes exceed a parser bound, contain duplicate or nonfinite values, or violate the physical contract, the local parser SHALL reject them before importing scientific packages. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_01_rejects_forged_requests` |
| VUD-02 | WHEN a valid survey is processed, the result SHALL preserve its input-byte hash, ray order and identifiers without adding truth claims or modifying the input. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_02_preserves_supplied_identity` |
| VUD-03 | WHEN supplied travel times, uncertainties or regularization change, the classical result SHALL solve the declared weighted, box-constrained slowness objective and pass an independent bounded-QP control. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_03_refutes_unbounded_or_unweighted_solves` |
| VUD-04 | WHEN a learned checkpoint is requested, inference SHALL verify its pinned digest, use the supplied observations and geometry, and retain the failed-comparator and out-of-domain evidence. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_04_rejects_checkpoint_substitution` |
| VUD-05 | WHEN an exported generation is altered or its physical diagnostics are inconsistent, verification SHALL reject it; historical v1 generations SHALL retain their explicit solve-then-clip status when reopened. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_05_rejects_forged_generations` |
| VUD-06 | WHEN the CLI receives malformed input or an existing output path, it SHALL exit nonzero and SHALL NOT report success or overwrite a generation. | `tests/adversarial/test_velocity_user_data_adversarial.py::test_adversarial_vud_06_cli_fails_closed` |
| VUD-07 | WHEN a visitor supplies a first-arrival CSV, the browser SHALL require a unique explicit map for ray ID, both endpoints, observed time and declared sigma plus explicit citation, rights and data-scope declarations; it SHALL retain the original file hash separately from the normalized request hash, calculate locally without API traffic, and refuse incomplete rows, ambiguous headers, invalid units/geometry or over-limit input. | `frontend/src/test/velocity-browser.test.ts::adversarial: rejects ambiguous CSV headers, incomplete rows and duplicate mappings` |
| VUD-08 | WHEN the visitor enables the pinned browser CNN, THE browser SHALL also compute a box-feasible null-space correction relative to the classical model, check the original ray operator, and export the corrected model and projection diagnostics. It SHALL identify the checkpoint and distinguish this browser combination from the separate offline v3.1 study. | `frontend/src/test/velocity-bounded-projection.test.ts` |
| VUD-09 | WHEN the visitor selects a resolution target, THE browser SHALL compute the corresponding column of the linearized free-face resolution operator using the submitted ray geometry, uncertainties and regularization. It SHALL export the response and active-cell count and identify the fixed-active-set limitation. | `frontend/src/test/velocity-resolution.test.ts` |
| VUD-10 | WHEN a visitor enables v3.1 refinement, THE browser SHALL use the pinned three-channel graph with its own fixed comparator, project relative to that comparator, and export all three results and identities. | `frontend/e2e/velocity-browser-calculator.spec.ts::v3.1 browser inference agrees with independent NumPy/PyTorch controls` |
| VUD-11 | WHEN a resolution target is selected, THE browser SHALL propagate independent declared time errors through the fixed-face inverse and report conditional velocity noise standard deviation and whether the target is active. It SHALL distinguish this from posterior uncertainty. | `frontend/src/test/velocity-resolution.test.ts::adversarial: propagates independent time noise through the fixed-face estimator` |
| VUD-12 | WHEN a browser result is reopened, THE browser SHALL verify its effective request hash, recompute the classical and any pinned learned/projection results, and reject changed numerical fields or claims. Original file identity remains declared unless separately verified. | `frontend/src/test/velocity-browser-replay.test.ts` and `frontend/e2e/velocity-browser-calculator.spec.ts::adversarial: v3.1 runs its pinned model, comparator and projection entirely in the browser` |
| VUD-13 | WHEN a regularization trade-off is requested, THE browser SHALL independently solve the same acquisition at bounded logarithmic weights and report data chi-square and first-difference roughness. The exported sweep SHALL be included in numerical replay. | `frontend/src/test/velocity-tradeoff.test.ts` |

Numerical controls: homogeneous cell-ray time agrees with distance/velocity to
1e-10 s. An independent SciPy bounded least-squares oracle matches interior and
active-limit solutions; the v2 projected KKT relative residual is at most
1e-9 after reconstructing the model from its serialized velocities. The browser
and Python active-limit control agree on 127 active cells, 134 active-set
iterations and selected velocity cells. Changed times/uncertainties/lambda
must change the corresponding actual result. This establishes the declared
quadratic solve on controls, not field accuracy. No known-truth error or
held-out score is invented for an unlabelled user survey.
