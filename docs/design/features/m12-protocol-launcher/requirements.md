# Explicit M12 protocol launch

Status: implemented; 26 focused Windows/POSIX launcher controls and a real
CPU `physics-v2 --fixture` child execution pass; the fixture is explicitly
rejected as acceptance evidence. The broader source-frozen declaration remains
unqualified after an input-inventory memory failure before execution.
Scientific protocols and checkpoints are unchanged. See the bounded
[launcher execution receipt](../../../validation/m12-launcher-forwarding-2026-10-27.md).

| ID | statement | gate |
| --- | --- | --- |
| ML-01 | THE launcher SHALL select only the literal historical-v1 or physics-v2 module after explicit external output validation and before scientific imports. | `tests/ops/test_m12_launcher.py::test_adversarial_cli_refuses_before_science`; `tests/ops/test_m12_launcher.py::test_exact_physics_protocol_forwarding` |
| ML-02 | WHEN physics-v2 training or verification is requested, THE launcher SHALL preserve its fixed forty-epoch protocol and refuse an alternative epoch count instead of silently ignoring it. | `tests/ops/test_m12_launcher.py::test_adversarial_physics_epoch_change_is_refused_before_science`; `tests/ops/test_m12_launcher.py::test_powershell_verify_does_not_silently_ignore_physics_epochs` |
| ML-03 | THE Windows and POSIX launchers SHALL expose explicit protocol selection without changing the historical default or allowing repository output. | `tests/ops/test_m12_launcher.py::test_adversarial_missing_output_cannot_default_to_repository`; `tests/ops/test_m12_launcher.py::test_exact_protocol_forwarding` |
| ML-04 | THE instructions SHALL retain negative comparator findings and distinguish real GPU training from launcher validation. | `tests/ops/test_m12_launcher.py::test_adversarial_physics_documentation_keeps_negative_verdict` |
