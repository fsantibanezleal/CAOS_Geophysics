# Product convergence ledger requirements

Date: 2026-10-03. Parent: the approved replacement product SDD, R-018.

| ID | statement | gate |
| --- | --- | --- |
| PC-001 | THE ledger SHALL enumerate every current product EARS requirement exactly once and retain its exact declared verification text. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_requirement_coverage_and_gate_drift`. |

| PC-002 | IF a requirement lacks a passed, source-bound gate receipt, THEN the ledger SHALL retain an unresolved or failed verdict rather than infer success from file presence, historical checkboxes or CI. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_pass_requires_checked_evidence`. |

| PC-003 | WHEN release verification is requested, THE checker SHALL fail unless every product requirement passes and the deployment is the single approved VPS service. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_release_rejects_partial_and_duplicate_deployment`. |

| PC-004 | IF evidence escapes the repository, changes bytes, or names a missing executable gate, THEN the checker SHALL reject the ledger. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_evidence_integrity_and_gate_existence`. |

| PC-005 | THE status review SHALL separate the legacy main release, merged replacement development and interrupted protected work, with current revision/PR/CI evidence and explicit remaining work. | `scripts/check_sdd_convergence.py::main` and `docs/design/plan-status-2026-10-03.md`. |
