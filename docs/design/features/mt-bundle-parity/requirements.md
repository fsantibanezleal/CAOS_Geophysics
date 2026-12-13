# MT bundle residual identity requirements

Scope: strict private M06 bundle re-import only. The original Linux receipts are immutable and remain private. No solver, canonical result, resource admission or release gate changes.

Legacy requirement IDs BP-01 through BP-04 are retained in their listed order.

| ID | statement | gate |
| --- | --- | --- |
| MTB-001 | WHEN an independently computed forward prediction differs only in binary64 rounding, THE verifier SHALL verify the stored prediction against physics and the residual against the exact stored prediction, not a second platform's prediction. | `tests/adversarial/test_mt_bundle_parity_sdd.py::test_adversarial_mt_bundle_parity_contract` |
| MTB-002 | WHEN a prediction or residual is scientifically altered and all content hashes are recomputed, THE verifier SHALL reject it. | `tests/adversarial/test_mt_bundle_parity_sdd.py::test_adversarial_mt_bundle_parity_contract` |
| MTB-003 | THE verifier SHALL retain existing model bounds, uncertainty, ownership, canonical-byte, tensor and hash checks. | `tests/adversarial/test_mt_bundle_parity_sdd.py::test_adversarial_mt_bundle_parity_contract` |
| MTB-004 | THE acceptance record SHALL identify the five-ZIP Linux verification as a historical private-host receipt, disclose that its ZIPs are absent from this checkout, and SHALL NOT count local fixtures as current host or deployment evidence. | `tests/adversarial/test_mt_host_receipt_boundary.py::test_adversarial_mt_host_receipt_boundary` |

Gates: tests/api/test_online_mt.py near-zero residual and rehashed corruption controls; existing API regression; independent actual-host ZIP verifier invocation.
