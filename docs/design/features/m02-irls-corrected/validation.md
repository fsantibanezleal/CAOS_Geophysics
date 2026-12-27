# Corrected IRLS focused controls

Full source-bound science, resource and host acceptance remain separate.

| requirement | adversarial check | gate |
| --- | --- | --- |
| CIR-01 | Original corrected positive and policy | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_01` |
| CIR-02 | Independent Jacobian parity | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_02` |
| CIR-03 | Bound and tied branch refusal | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_03` |
| CIR-04 | Invalid predictor guards | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_04` |
| CIR-05 | Iteration and resource caps | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_05` |
| CIR-06 | Rehashed replay drift | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_06` |
| CIR-07 | Historical epoch separation | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_07` |
| CIR-08 | Expired native tail retained; full matrix remains separately required | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_08` |
| CIR-09 | Changed input and replay identities | `tests/adversarial/test_corrected_irls_traceability.py::test_adversarial_cir_09` |
