# Independent metadata reconciliation evidence

Main read the historical source foundation and approved phase contracts, then independently ran SHA-256 over the complete original `data/raw/stead/metadata.csv` in the preserved phase worktree. Actual size 402,560,190 bytes; actual SHA-256 `9b9007406ebfef8c182060c8bb4266d29bbc433985f91f7e2dc476c8aca08efe`. Its existing tracked metadata aggregate has SHA-256 `6059e78501acfae60211c08627a17cb3f0cce6c97430da04a37cc8601c66480b`, and matches URL, byte count and raw digest, with 1,265,657 rows. Original/profile bytes were not changed. No waveform or hold-out trace was opened.

The current ledger status is no longer the stale user-reported lead. The extension accepts a verified metadata link only with a hash-bound aggregate schema/source identity and rejects path traversal/absolute paths/Windows device aliases, missing/changed/rehashed inconsistent evidence, wrong format/status, duplicate JSON keys, nonfinite constants, false waveform claims, Boolean row counts and oversized profiles. The older unverified state is retained in an explicit legacy fixture. Both states still reject generic acquisition, without creating a raw-storage directory or expanding fetch rights.

Primary checks refreshed: [official STEAD repository](https://github.com/smousavi05/STEAD) declares CC BY 4.0 and points users to SeisBench; [official SeisBench format](https://seisbench.readthedocs.io/en/stable/pages/data/data_format.html) separates metadata CSV and waveform HDF5. These references establish distribution/format context, not the workstation's hash or scientific performance. The earlier wrong SeisBench documentation URL returned an error; the actual nested data-format page was located from official documentation. No false successful access is asserted.

Initial source tests: 54 pass in 0.78 s; Ruff passes. Independent full data/ingest run with the actual pinned 121,295,137-byte author archive explicitly enabled: 101 pass, one Windows symlink-privilege skip in 5.34 s. No fetch runs in tests. The archive is re-checked, selectively extracted and profiled with original missing values and physical ineligibility retained. Artifact guard passes the existing 20-case/120-run/348-result matrix; M13 model/23-waveform/QC/hash guard, template, content, CI-budget and ledger structural checks pass. The latter still reports 18 unresolved requirements and one failed learned-velocity requirement, not release acceptance. `git diff --check` passes. This metadata fix does not close the full source catalogue, M08/M13 release, resource or product requirements.


# Focused validation controls

Portable controls do not establish full native, browser, field or host acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| SS-001 | Execute test_stead_is_unverified_provider_metadata_only focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_stead_source_reconciliation_01` |
| SS-002 | Execute test_verified_metadata_evidence_rejects_drift focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_stead_source_reconciliation_02` |
| SS-003 | Execute test_source_allowlist_and_link_only focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_stead_source_reconciliation_03` |
| SS-004 | Execute test_stead_verified_metadata_profile focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_stead_source_reconciliation_04` |
