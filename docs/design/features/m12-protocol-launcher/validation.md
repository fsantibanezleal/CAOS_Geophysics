| requirement | adversarial check | gate |
| --- | --- | --- |
| ML-01 | Plant repository-owned and otherwise invalid output destinations for both protocol selectors; require refusal before the scientific module is modified or imported. | `tests/ops/test_m12_launcher.py::test_adversarial_cli_refuses_before_science` |
| ML-02 | Request a changed epoch count for training and verification; require a closed refusal and prove the scientific subprocess is never launched. | `tests/ops/test_m12_launcher.py::test_adversarial_physics_epoch_change_is_refused_before_science` |
| ML-03 | Omit the output destination and attempt to inherit a repository default; require explicit refusal before creating output. | `tests/ops/test_m12_launcher.py::test_adversarial_missing_output_cannot_default_to_repository` |
| ML-04 | Plant instructions that could imply a successful learned comparison; assert the frozen negative comparator verdict and fixture-only boundary remain explicit. | `tests/ops/test_m12_launcher.py::test_adversarial_physics_documentation_keeps_negative_verdict` |
