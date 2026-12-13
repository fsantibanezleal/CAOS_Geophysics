# Local-account access adversarial validation

Each check plants a hostile or ambiguous profile, account, response, or client state. The tests cited here are actual gates; intercepted browser runs are not presented as live VPS evidence.

| requirement | adversarial check | gate |
| --- | --- | --- |
| LA-001 | Inject an unknown or unavailable auth profile and verify private controls stay closed while all six public routes remain reachable. | `frontend/e2e/local-access.spec.ts::adversarial: unknown/unavailable profiles fail private closed without blocking six public routes or replay` |
| LA-002 | Attempt registration, forgotten-password, and reset calls under local mode; verify every call is rejected before CSRF or mutation traffic. | `frontend/src/test/local-access.test.ts::adversarial: local mail actions make no unsafe request` |
| LA-003 | Open private project and MT routes without a session; verify the UI denies entry before project, asset, or job requests. | `frontend/e2e/local-access.spec.ts::adversarial: direct private project and MT URLs deny guests before project/upload/server-job requests` |
| LA-004 | Fail auth-profile discovery and verify public routes and browser-only MT/M13 controls do not silently fall back to server access. | `frontend/e2e/local-access.spec.ts::adversarial: unknown/unavailable profiles fail private closed without blocking six public routes or replay` |
| LA-005 | Supply bad login, switch accounts, expire the session, and complete a stale probe after logout; verify passwords/private state are cleared and stale ownership is not restored. | `frontend/e2e/local-access.spec.ts::adversarial: invalid login clears secret; account switch and expiry clear private state` |
| LA-006 | Switch between two local accounts with separate projects; verify the prior account's project identifiers disappear and cross-owner IDs remain inaccessible. | `frontend/e2e/local-access.spec.ts::adversarial: invalid login clears secret; account switch and expiry clear private state` |
| LA-007 | Render the login panel under the browser layout control and verify its labelled controls remain usable; the complete language/theme/viewport sweep is a separate gate recorded in the evidence. | `frontend/e2e/local-access.spec.ts::adversarial: direct private project and MT URLs deny guests before project/upload/server-job requests` |
| LA-008 | Return an unrecognized external-backup deletion status and verify the client rejects it rather than claiming erasure. | `frontend/src/test/local-access.test.ts::adversarial: unknown deletion status is rejected` |
| LA-009 | Plant an in-checkout evidence/DB path and a broad deletion target; verify the harness rejects them and accepts only the exact generated disposable sibling outside the checkout. | `frontend/src/test/local-qa-storage.test.ts::adversarial: refuses evidence and databases inside the checkout` |

## Evidence boundary

The intercepted Playwright suite proves browser behavior against controlled protocol responses. The opt-in real-local-API suite creates a disposable SQLite database beside its external evidence directory, removes only that generated database after the server exits, and proves loopback HTTP ownership behavior. Neither proves public-host HTTPS, production account provisioning, heavy-job admission, or scientific release acceptance. The browser matrix and actual-host gates remain separate release evidence.
