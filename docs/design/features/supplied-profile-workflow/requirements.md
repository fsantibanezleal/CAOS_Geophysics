# Supplied profile processing requirements

Status: planned

The bounded local ERT and first-arrival pipelines exist, but broad source-format
coverage, complete app integration, actual field eligibility and release
acceptance remain open.

| ID | statement | gate |
| --- | --- | --- |
| SPW-001 | WHEN a user supplies an ERT or first-arrival profile, THE pipeline SHALL require an explicit supported format, coordinate frame, source provenance, rights declaration, units and uncertainty policy before parsing or solving. | `tests/data/test_supplied_profiles.py` and `scripts/process_supplied_profile.py` |
| SPW-002 | WHEN a supplied profile is processed, THE pipeline SHALL verify original bytes and size limits, call the canonical method, preserve training and held-out partitions, and report convergence, physical checks and predictive verdicts without treating synthetic controls as field evidence. | `tests/data/test_supplied_profiles.py` |
| SPW-003 | WHEN a result is exported or imported, THE workflow SHALL bind the result to the original input and method identities, publish exclusively without overwriting an existing result, and reject tampered or incomplete content. | `tests/data/test_supplied_profiles.py` |
| SPW-004 | IF input provenance, rights, format, numerical acceptance or held-out checks fail, THEN THE workflow SHALL retain the failure diagnostics and SHALL NOT label the result as a successful field inversion. | `tests/data/test_supplied_profiles.py` and `docs/design/features/supplied-profile-workflow/design.md` |
| SPW-005 | WHEN a visitor declares a supported local profile, source, rights and physical conventions, THE browser SHALL run the shared strict QC parser locally, preserve all rows and source hashes in an export, and keep uncertainty and model eligibility unresolved. | `frontend/e2e/profile-qc.spec.ts` and `tests/data/test_profile_ingestion.py` |
