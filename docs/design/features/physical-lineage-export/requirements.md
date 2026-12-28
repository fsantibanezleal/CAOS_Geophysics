# Physical child lineage export

Parent requirements are [R-004 and R-011](../../SDD.md). This bounded API
feature applies to published physical gravity correction and transform children.

| ID | Requirement | Gate |
| --- | --- |
| PLE-001 | An authenticated owner SHALL be able to export a successful physical child with every ancestor dataset and each producing request and result. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_001_correction_export` |
| PLE-002 | Export SHALL verify the existing custody and producer chain in one caller-owned snapshot. Missing, foreign, or inconsistent artifacts fail closed. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_002_custody` |
| PLE-003 | The portable archive SHALL preserve exact stored bytes, source rights, units, uncertainty, parameters, verdicts and parent links. It excludes the original raw asset. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_003_exact_members` |
| PLE-004 | Offline verification SHALL check archive bounds, exact members, byte hashes and producer links. A matching hash SHALL not establish the identity of an offline sender or scientific validity. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_004_tampering` |
| PLE-005 | An authenticated owner SHALL be able to inspect the complete audited root-to-selected dataset lineage, including each producer and its scientific verdict. | `tests/adversarial/test_lineage_export_adversarial.py::test_adversarial_ple_005_owner_boundary` |
