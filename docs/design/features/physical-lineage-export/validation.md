# Validation

Run `tests/api/test_physical_lineage_bundle.py` with
`GEOPHYSICS_SCIENCE_TEST_PYTHON` pointing to the existing pinned science
environment. Tests publish real correction and transform fixture bytes through
the physical ledger, round-trip the archive, retain the non-passing transform
case, reject foreign owners and tampered or unsafe archives, and exercise HTTP
authentication and nonphysical rejection.

These tests do not establish native host admission, external scientific
validation, or deployment. The existing host and release gates remain in force.

`tests/api/test_physical_transform_lineage_http.py` additionally publishes
actual scientific fixture bytes through the caller-owned transform transaction
and reads the root, correction, transform and export through authenticated HTTP.
Both passing and non-passing transform cases, foreign ownership and changed
stored bytes are checked. Its portable isolated ledger does not contain the
complete root custody history, so the fixture explicitly bypasses startup
reconciliation. It does not exercise native worker launch or host admission.

| requirement | adversarial check | gate |
| --- | --- | --- |
| PLE-001 | Roundtrip actual correction bytes and reject foreign ownership. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_001_correction_export` |
| PLE-002 | Break a producer edge after rehashing and require rejection. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_002_custody` |
| PLE-003 | Compare exact original derived bytes and exclude raw bytes. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_003_exact_members` |
| PLE-004 | Reject compressed, traversing and altered archive members. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_004_tampering` |
| PLE-005 | Reject unauthenticated, foreign and unfinished jobs; inspect published lineage. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_005_owner_boundary` |
