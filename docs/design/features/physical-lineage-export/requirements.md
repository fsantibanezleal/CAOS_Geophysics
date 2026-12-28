# Physical child lineage export

Parent requirements are [R-004 and R-011](../../SDD.md). This bounded API
feature applies to published physical gravity correction and transform children.

| ID | Requirement |
| --- | --- |
| PLE-001 | An authenticated owner can export a successful physical child with every ancestor dataset and each producing request and result. |
| PLE-002 | Export verifies the existing custody and producer chain in one caller-owned snapshot. Missing, foreign, or inconsistent artifacts fail closed. |
| PLE-003 | The portable archive preserves exact stored bytes, source rights, units, uncertainty, parameters, verdicts and parent links. It excludes the original raw asset. |
| PLE-004 | Offline verification checks archive bounds, exact members, byte hashes and producer links. A matching hash does not establish the identity of an offline sender or scientific validity. |
| PLE-005 | An authenticated owner can inspect the complete audited root-to-selected dataset lineage, including each producer and its scientific verdict. |
