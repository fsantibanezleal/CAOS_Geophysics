# Restricted maintenance recovery requirements

Host acceptance remains separately required.

Traceability: ORC-NNN corresponds to R-OPS followed by the original sequence number N. The sequence is unchanged.

| ID | Statement | Gate |
| --- | --- | --- |
| ORC-001 | WHILE all declared writers and activation sources are stopped and masked and ingress is in maintenance, THE tooling SHALL validate fresh path-bound maintenance evidence before and after reading coherent SQLite and immutable bytes. | `tests/ops/test_backup.py::test_maintenance_rejection` |
| ORC-002 | WHEN a backup is requested, THE tooling SHALL create only a new restricted directory containing an age-encrypted bounded snapshot, cumulative encrypted recovery authority and private receipt; it SHALL reject unknown schema, foreign-key drift, active jobs, orphaned or changed bytes and interrupted staging. | `tests/ops/test_backup.py::test_source_rejection` |
| ORC-003 | IF any input/output path is relative, linked, overlapping, unsafe or already occupied, THEN THE tooling SHALL reject it without overwriting existing directories, files or keys. | `tests/ops/test_backup.py::test_path_rejection` |
| ORC-004 | WHEN restoring an older snapshot, THE tooling SHALL require the independently trusted latest encrypted authority hash, reconcile its cumulative tombstones, remove deleted project rows/bytes only inside the newly created target, revoke sessions, recalculate quota and validate surviving immutable files. | `tests/ops/test_backup.py::test_deleted_project_cannot_return` |
| ORC-005 | IF archive members contain traversal, links, duplicates, unknown names, unsupported schema, excessive bytes/count, missing files or mismatched hashes, THEN THE tooling SHALL fail before accepting a restore target. | `tests/ops/test_backup.py::test_archive_rejection` |
| ORC-006 | WHEN a snapshot or tombstone checkpoint is produced, THE encrypted authority SHALL retain preceding tombstones and snapshot retention provenance; restore SHALL reject an unregistered, expired or deployment-mismatched snapshot and preserve the encrypted originals. | `tests/ops/test_backup.py::test_authority_rejection` |
| ORC-007 | THE operations guide SHALL state the trust boundary, deletion checkpoint gap, published retention behavior, exact commands and a separate actual-host drill with no claim it ran. | `tests/ops/test_backup.py::test_operational_contract` |
| ORC-008 | THE tooling SHALL use the maintained age executable without implementing cryptography, store plaintext only under an explicit restricted scratch parent, bound subprocess/decryption/archive work and redact failures from public logs. | `tests/ops/test_backup.py::test_age_failure` |
| ORC-009 | WHEN shared revision 0003 contains gravity or EDI observations, THE inventory SHALL dispatch only the reviewed gravity-station-csv/v1 and edi-strict-envelope/v1 modalities and their exact QC/M05/M06 methods, bind raw/dataset/request/result identities and M06's successful same-dataset M05 receipt, and reject unknown variants without changing application/database code. | `tests/ops/test_backup.py::test_encrypted_roundtrip` |
