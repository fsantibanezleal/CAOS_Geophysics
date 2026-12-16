# Convergence validation

| requirement | adversarial check | gate |
| --- | --- | --- |
| PC-001 | Remove or duplicate a requirement and change its gate. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_requirement_coverage_and_gate_drift` |
| PC-002 | Mark a requirement passed without measured evidence. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_pass_requires_checked_evidence` |
| PC-003 | Attempt release with incomplete or duplicate origins. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_release_rejects_partial_and_duplicate_deployment` |
| PC-004 | Change evidence or point outside the repository. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_evidence_integrity_and_gate_existence` |
| PC-005 | Check missing executable gates and invalid release state. | `tests/test_sdd_convergence.py::TestConvergence::test_adversarial_evidence_integrity_and_gate_existence` |
