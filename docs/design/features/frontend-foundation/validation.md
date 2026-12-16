# Adversarial validation matrix

Legacy requirement IDs are retained in this conversion mapping: R-FF01 → FNF-001, R-FF02 → FNF-002, R-FF03 → FNF-003, R-FF04 → FNF-004, R-FF05 → FNF-005, R-FF06 → FNF-006, R-FF07 → FNF-007, R-FF08 → FNF-008.

| requirement | adversarial check | gate |
| --- | --- | --- |
| FNF-001 | Duplicate or reorder a route in the shared manifest; require shell, router and legacy entrypoint parity to fail. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| FNF-002 | Switch build mode and plant a stale Pages basename or broken direct route; require legacy URLs to remain compatible and single-origin URLs to stay root-relative. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| FNF-003 | Plant an invalid digest, ambiguous units/coordinates, incompatible shape, field result with synthetic truth or missing provenance; require typed boundary refusal. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| FNF-004 | Supply a remote/escaping API URL, unexpected content type, failed status or missing CSRF token; require a typed failure and no manufactured payload. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| FNF-005 | Override a shared-shell font, palette or chrome token; require the centralized shell token contract to fail. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| FNF-006 | Mark the legacy static release as the new target or remove one of the six architecture boundaries; require EN/ES light/dark content to distinguish live from planned. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| FNF-007 | Remove an existing EDI screen/figure or expose an unreleased operation as runnable; require scientific regression and route visibility checks to fail. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
| FNF-008 | Navigate all six routes on desktop and phone in both locales; plant horizontal overflow or a browser error and require rendered QA to reject it. | `tests/adversarial/test_frontend_specs_adversarial.py::test_adversarial_frontend_foundation_contract` |
