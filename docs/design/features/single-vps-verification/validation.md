# Single VPS verification validation

| requirement | adversarial check | gate |
| --- | --- | --- |
| SV-001 | Reject malformed origins, credentials, paths and ports. | `tests/ops/test_single_vps_verification.py::test_adversarial_origin_contract` |
| SV-002 | Change a remote asset after building the local inventory. | `tests/ops/test_single_vps_verification.py::test_adversarial_exact_build_and_routes` |
| SV-003 | Return an HTML fallback or malformed profile. | `tests/ops/test_single_vps_verification.py::test_adversarial_api_boundary` |
| SV-004 | Supply an oversized body or redirect. | `tests/ops/test_single_vps_verification.py::test_adversarial_transport_bounds` |
| SV-005 | Supply stale inventory, duplicate releases or insufficient capacity. | `tests/ops/test_single_vps_verification.py::test_adversarial_retention_and_capacity` |
| SV-006 | Attempt to overwrite the existing receipt. | `tests/ops/test_single_vps_verification.py::test_adversarial_receipt_and_no_overwrite` |
