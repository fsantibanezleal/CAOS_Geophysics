# Protected profile result-view requirements

Status: planned

This feature defines how actual protected profile results are inspected in the
shared App workbench. A local layout pass is not solver acceptance, host
admission or release acceptance. The remaining device/theme/result-state review
is still open.

| ID | statement | gate |
| --- | --- | --- |
| PL-001 | WHEN a profile result is selected, THE workbench SHALL render its native triangular model cells at equal physical scale in metres, preserve the returned mesh, and keep sensor overlays noninteractive; keyboard inspection SHALL move between native cell indices. | `frontend/e2e/protected-profile-results.spec.ts` |
| PL-002 | WHEN a result is inspected, THE workbench SHALL retain the original observation rows, predicted values, signed residuals, QC and held-out records, and SHALL bind inspection state and export to the selected result hash. | `frontend/e2e/protected-profile-results.spec.ts` |
| PL-003 | WHEN the shared workbench is mounted, THE profile view SHALL use one shared method selector, separate processing and inspection disclosures, and preserve the shared shell's fonts, tokens and six-route boundary. | `frontend/src/test/project-instrument-mount.test.tsx` and `frontend/src/test/foundation-routes.test.ts` |
| PL-004 | WHEN the protected result workflow is exercised, THE browser journey SHALL cover both supported profile methods, English and Spanish, light and dark themes, and desktop and phone viewports without horizontal overflow or page errors; a shallow physical model SHALL NOT be stretched or cropped to satisfy a display-area threshold. | `frontend/e2e/protected-profile-results.spec.ts` and `docs/design/features/profile-phone-layout/validation.md` |
| PL-005 | WHEN a stored result is replayed, THE interface SHALL identify it as inspection of a stored result and SHALL NOT imply that the numerical solve is running in the browser. | `frontend/e2e/protected-profile-results.spec.ts` |
