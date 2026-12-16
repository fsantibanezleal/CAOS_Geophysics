# Single-VPS release verification requirements

This implements the read-only verification part of the approved product R-017 and operating amendment, not a deployer or scientific acceptance waiver.

| ID | statement | gate |
| --- | --- | --- |
| SV-001 | The verifier SHALL accept exactly one HTTPS origin, without user information, query, fragment or project base. | `tests/ops/test_single_vps_verification.py::test_adversarial_origin_contract` |
| SV-002 | The verifier SHALL hash every regular file in the explicit completed frontend build and compare the same bytes remotely, including all six direct SPA routes. It SHALL reject links, unsafe paths, missing/changed files and bounded-byte violations. | `tests/ops/test_single_vps_verification.py::test_adversarial_exact_build_and_routes` |
| SV-003 | The verifier SHALL check the actual local auth profile and anonymous private-project refusal using GET only, without an account secret or cookie. Wrong HTTP status, content encoding, redirect or API body SHALL fail. | `tests/ops/test_single_vps_verification.py::test_adversarial_api_boundary` |
| SV-004 | Network operations SHALL retain normal certificate/hostname verification, reject all redirects and bound each body by the locally known size plus one byte. No decompression, proxy autodiscovery, login, upload, job, bake, service or filesystem deletion SHALL occur. | `tests/ops/test_single_vps_verification.py::test_adversarial_transport_bounds` |
| SV-005 | The optional operator-reviewed host inventory SHALL require exactly current plus two distinct rollback releases and enough measured free disk/memory for the stated additional release and active-job reserves. Integers SHALL not accept booleans, negative values or overflow. | `tests/ops/test_single_vps_verification.py::test_adversarial_retention_and_capacity` |
| SV-006 | A verification receipt SHALL never imply scientific, browser, worker or full-release acceptance. CLI output SHALL be written only to an explicit new file, with exclusive creation and no overwrite. Private host/deploy evidence belongs outside the public product repository. | `tests/ops/test_single_vps_verification.py::test_adversarial_receipt_and_no_overwrite` |
