# Focused validation controls

Portable controls do not establish full native, browser, field or host acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| RF-001 | Execute test_adversarial_frontend_foundation_contract focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_rebuild_01` |
| RF-002 | Execute test_adversarial_frontend_foundation_contract focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_rebuild_02` |
| RF-003 | Execute test_adversarial_api_frontend_lifecycle_contract focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_rebuild_03` |
| RF-004 | Execute test_adversarial_frontend_foundation_contract focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_rebuild_04` |
