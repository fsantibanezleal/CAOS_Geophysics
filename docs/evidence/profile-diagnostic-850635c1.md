# Protected profile diagnostic qualification

Candidate `850635c19cd3bd08dab1d936887e296e92cc40c8` passed the isolated
host run. Receipt `/var/lib/geophysics-deploy/profile-diagnostic-850635c1/qualification.json`
has SHA-256 `2d04ee5e1d5820730c7042ab6e11c42e05b36fb9cdd5f5274fd59c2428e0f9f8`.
Both jobs reported no failure, proved extinction and completed their guardians.
The driver checked numerical verdicts, original bytes, bundle round trips and
owner isolation. Production was not activated.

| Method | Wall seconds | Result SHA-256 |
| --- | ---: | --- |
| ERT topographic profile | 171.67 | `c6eb961da102ef7f410357df87eef3f572c25e1d9408353426dcb12258c0bf20` |
| Traveltime first-arrival profile | 285.30 | `fb5ee4d2323e1cf9ec71029ee6ff331b30edbae4ddd949be4b632a9c9eff15c0` |

The previous diagnostic receipt `f4af5b1b53644d711542bf54c723d402476a728dcb9755ca32004ec49637438c`
failed before launch. A bounded guardian probe located `manager_library_changed`.
The installed systemd library was verified against the local package database
and its current digest pinned in the new isolated configuration. Earlier
configuration, sudoers and failed custody were preserved. This is host
qualification evidence for the named candidate, not production acceptance.

## Focused cancellation and retained custody

An additional authenticated ERT job, `f80d24c9-c4b3-4c73-8bea-f3186112eebf`,
was cancelled after observing the exact live systemd service. The API/worker
recorded `cancelled` / `user_cancelled`, with no result key. The original bytes
and result-unavailable API responses were checked. The root receipt at
`/srv/fasl-data/geophysics-profile-diagnostic-custody-850635c1/f80d24c9-c4b3-4c73-8bea-f3186112eebf.receipt.json`
has SHA-256 `0c99fe2a2465a231af7242d07fdd1716b3f75ab238ba51045e340ddef3d34743`.
It records `owner_cancel`, a completed guardian, proved extinction, exact group
removal and no supervisor failure. The service has MainPID 0 and no control
group; the guardian scope is inactive. The private stage retains the matching
execution receipt and empty stderr, as required for cancelled work.

The ad hoc driver exited on its final assertion because it incorrectly expected
the cancelled stage to be removed. Subsequent read-only checks verified the
retained stage and receipt hash, database state and manager state. No rerun or
custody cleanup was performed. This is an independently verified cancellation observation, not a clean driver pass.

## Remaining admission

This lane uses an isolated fixed account and candidate-bound configuration.
It does not establish admission for a complete release. For the final immutable
release, verify the source, interpreter, dependency closure, configuration and
narrow launcher bindings. Exercise the documented restricted DynamicUser
runner, actual worker/launcher/guardian loss and recovery, and wall, memory and
scratch interventions with retained evidence. Collect at least 20 nominal
jobs per admitted method, nearest-rank p95 wall/RSS/scratch, host minimum
available memory/disk and the worker/API/controller/scratch capacity inventory.
Check upper and malformed controls, CPU accounting scope, and release/rollback
inventory. Complete integrated release and HTTPS acceptance before cutover.
The diagnostic receipts explicitly set `cpu_accounting_admitted` and
`host_admission` to false.
