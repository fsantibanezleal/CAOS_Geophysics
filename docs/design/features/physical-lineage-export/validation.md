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
