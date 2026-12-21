# Historical M01 current-stage integration summary

Status: superseded

This October 8, 2026 integration summary is retained as a traceability record. It
is not a second live specification. Its six `MC-*` statements restated the
owner-approved product SDD and the detailed physical persistence and result
inspection contracts. Those live contracts and their acceptance status remain
in force; superseding this duplicate does not pass or waive any gate.

| Historical statement | Current binding requirements |
|---|---|
| MC-01: owned projects preserve immutable original physical station JSON and do not infer field metadata. | `docs/design/SDD.md` R-002, R-003; `docs/design/features/physical-json-boundary/requirements.md`; `docs/design/features/profile-incomplete-custody/requirements.md` |
| MC-02: corrections and transforms execute bounded scientific children and preserve immutable lineage. | `docs/design/SDD.md` R-004, R-006, R-007; `docs/design/features/physical-terminal-transaction/requirements.md`; `docs/design/features/physical-owned-spd/requirements.md` |
| MC-03: publication, cancellation, reservations, retained cleanup debt and deletion remain coherent through failure cuts. | `docs/design/SDD.md` R-002, R-007, R-011, R-017; `docs/design/features/physical-terminal-transaction/requirements.md`; `docs/design/features/profile-incomplete-custody/requirements.md` |
| MC-04: owner-selected result inspection shows measured values, uncertainty, transforms, residuals, ancestry and export provenance. | `docs/design/SDD.md` R-006, R-011, R-013, R-014; `docs/design/features/m02-result-inspection/requirements.md` |
| MC-05: internal accounts and resource admission protect writes and VPS jobs; email and off-host backup are not prerequisites. | `docs/design/SDD.md` scope and R-002, R-006, R-007; `docs/design/features/physical-json-boundary/requirements.md`; approved workflow in issue #150 |
| MC-06: VPS activation requires integrated scientific, resource, storage, cancellation and browser evidence with two rollback releases. | `docs/design/SDD.md` R-007, R-017; `docs/design/features/single-vps-service/requirements.md`; `docs/design/features/single-vps-verification/requirements.md` |

The release ledger at `docs/design/convergence.json`, its current-source
receipts, the single-origin deployment verifier and the private actual-host
acceptance records remain the authorities for pass/fail/unresolved status. This
crosswalk changes no verdict and does not authorize activation.
