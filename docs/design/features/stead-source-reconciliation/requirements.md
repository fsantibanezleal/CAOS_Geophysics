# Stead Source Reconciliation requirements

Original identifiers follow the original requirement order. Full acceptance remains governed by the feature design and convergence ledger.

Traceability: SS-NNN corresponds to SS followed by the original sequence number N. The sequence is unchanged.

| ID | Statement | Gate |
| --- | --- | --- |
| SS-001 | THE ledger SHALL distinguish user-reported-unverified links from independently locally verified metadata, without turning either into a raw acquisition or mirror. | `tests/data/test_sources.py::test_stead_is_unverified_provider_metadata_only` |
| SS-002 | WHEN verified metadata is declared, THE loader SHALL require a hash-checked tracked aggregate profile, bind its schema/source URL/byte count/raw SHA to the entry and reject missing, tampered, unsafe or inconsistent evidence. | `tests/data/test_sources.py::test_verified_metadata_evidence_rejects_drift` |
| SS-003 | THE extension SHALL preserve provider-link-only rights, no raw storage key, no general fetch-host expansion, and no waveform/training/generalization claim from metadata verification. | `tests/data/test_sources.py::test_source_allowlist_and_link_only` |
| SS-004 | THE independent main review SHALL re-hash the actual 402,560,190-byte metadata in the phase worktree, match its existing profile, and persist the verification without publishing private originals. | `tests/data/test_sources.py::test_stead_verified_metadata_profile` |
