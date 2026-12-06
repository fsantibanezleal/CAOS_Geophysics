# Local repository workflow requirements

Status: planned

The repository workflow has implementation and regression evidence, but its
complete current-checkout, release, and consumer acceptance matrix is not yet
closed. These requirements remain planned until that matrix passes.

| ID | statement | gate |
| --- | --- | --- |
| REP-001 | WHEN a developer initializes or launches the repository, THE workflow SHALL verify supported runtimes, pinned dependency identities, configured external data and temporary roots, required artifacts and active services before reporting readiness. | `scripts/check_readiness.py` and `tests/test_local_bootstrap.py` |
| REP-002 | WHEN artifacts are generated, THE workflow SHALL write into a fresh external staging tree, bind authored inputs and staged payload hashes, and SHALL keep generated measurements, models and checkpoints out of the tracked release tree. | `tests/test_bootstrap_regressions.py` |
| REP-003 | WHEN a staged release is admitted, THE workflow SHALL validate version, catalog coverage, schemas, readiness and payload identity before promotion, and SHALL restore prior targets if any replacement step fails. | `tests/test_candidate_release_integrity.py` and `tests/ops/test_service_release.py` |
| REP-004 | IF initialization, generation, admission, service startup or rollback fails, THEN THE workflow SHALL return a failing status, preserve recoverable evidence, and SHALL NOT report a successful release or healthy application. | `tests/adversarial/test_adoption_defects_0_15_001.py` |
