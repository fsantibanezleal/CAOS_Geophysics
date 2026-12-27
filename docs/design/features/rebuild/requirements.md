# Rebuild requirements

Original identifiers follow the original requirement order. Full acceptance remains governed by the feature design and convergence ledger.

Traceability: RF-NNN corresponds to R-F followed by the original sequence number N. The sequence is unchanged.

| ID | Statement | Gate |
| --- | --- | --- |
| RF-001 | WHEN a new family is selected, THE workbench SHALL change geometry, measurement axes and available solvers. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| RF-002 | WHEN replay iteration changes, THE workbench SHALL render the saved model for that iteration. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| RF-003 | IF a result cannot be loaded, THE app SHALL display an actionable error rather than a numerical fallback. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_api_frontend_lifecycle_contract` |
| RF-004 | THE numerical release SHALL use finite-value and objective checks independent of UI labels. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
