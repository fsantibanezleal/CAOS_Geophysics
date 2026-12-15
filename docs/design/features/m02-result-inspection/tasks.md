# M02 result inspection tasks

Status: approved scope; the local native projection, strict TypeScript wire
parser, owner-scoped API read route, bounded replay child, and fit/frame controls
are implemented in this branch. Focused local tests and the frontend production
build pass. One actual-uploaded-result cross-owner API denial is now tested
before replay spawn. Broader API adversarial coverage, independent visual
acceptance, noise-refit/evaluation views, measured host resource evidence, and
release activation remain open. These are not full inspection or product
acceptance.

1. Review wire, normalized dataset and existing worker/result dispatch with the
   controller; agree method IDs and explicit source/host admission. MV-06/07/12.
2. Implemented local `gravity_survey_view.project_verified_calibration`: whole
   native calibration replay precedes projection; L2, legacy IRLS stage books,
   and corrected CPU2 pooled fits retain actual frame history, all 8 candidates
   and 24 folds, physical bounds/units, development-only predictions/residuals,
   explicit hashes and false scientific claims. Five focused native tests pass
   on actual authored workflows, including no-optimizer inspection and tamper
   refusal. This remains a local leaf; bounded worker integration is pending.
   MV-01/02/03/04.
3. Added closed TypeScript wire parsing and six adversarial parser tests; focused
   Vitest and `tsc --noEmit` pass. Python/TypeScript shared actual-packet parity,
   altered source/geometry replay controls, and browser UI tests remain pending.
   MV-05.
4. API implementation: `GET /jobs/{job_id}/inspection` reuses the owned project,
   job and dataset checks, verifies the immutable stored result receipt, and
   invokes the configured M02 interpreter as a separate child. The child
   reconstructs the source-bound calibration request, restores native tuple
   types from the typed JSON result, verifies the complete archive, then emits
   one selected actual fit/frame. The API serializes replay requests with a
   process-local single slot, caps input/output bytes, bounds child address
   space on POSIX, and kills it at the configured wall limit. No cache is used;
   every request replays current stored bytes and the pinned runtime. It never
   replays on the request event loop. An uploaded one-cell Choclo control passed
   through the authenticated API and child locally. No actual-host latency/RSS
   receipt or multi-process concurrency proof has been collected. MV-06/13.
5. Compose isolated shared-base workbench/course and actual linked graphs,
   physical density, failure and fixed-stage readouts; supply reviewed mounting
   patch without modifying other modes. MV-08/09/11/12. Partial UI progress:
   added `GravityDensityView.tsx`, a Three.js volume composed from actual active
   cell bounds and signed returned densities, with orbit/zoom/pan, elevation
   slicing and explicitly display-only vertical exaggeration. It is mounted in
   the existing authenticated M02 result instrument; the 2D response/residual
   plots remain alongside it. The Three.js payload is lazy-loaded on opening the
   view. Focused physical-array tests (4), TypeScript, production build, and
   authored-fixture desktop/mobile WebGL checks pass; the canvas orbit responds
   to keyboard arrows and retains its camera when view controls change. Browser
   screenshots with an actual uploaded M02 result and the complete theme,
   viewport, linked-chart, and keyboard acceptance matrix remain open, so
   MV-08/09/12 remain open. The latest UI adds selectors for fit 0–24 and frame
   index, a deliberate server replay action, the selected returned 3D volume,
   exact fit/frame hashes and all eight candidate/24 fold verdicts. It does not
   claim that selecting a frame reruns the solver. Its focused Playwright
   journey passed on an actual uploaded prism result in desktop English/light
   mode: replay returned the selected 3D frame and all 24 fold rows. The run
   saved `m02-native-fit-inspection.png` under the Playwright evidence directory;
   this local screenshot is not host acceptance. The responsive browser matrix
   for this section remains open. The result now also replays the actual recorded
   accepted density states, with φ and normalized KKT diagnostics; its terminal
   frame must equal the returned inverse exactly. Focused browser evidence uses a
   synthetic two-state fixture and is recorded in `ui-volume-qa-2026-11-01.md`;
   uploaded-result replay on a real child result is documented below, with the
   complete UI and scientific acceptance matrices still open.
   The uploaded-survey starter now uses a 4 × 4 × 3 (48-cell) mesh with
   easting/northing/elevation controls bounded by the 4,096-cell contract.
   Regeneration preserves physical extents and the common feasible prior
   interval, activates the new mesh, and resets per-cell initial/reference
   values. Nine focused frontend tests and the production build pass. The
   existing full 48-cell frozen synthetic calibration also passes; preflight
   estimates 628,684,560 bytes for 144 source/fitting rows, below the 2 GiB
   allocation ceiling. This is not measured RSS or uploaded-data acceptance;
   details are recorded in `docs/validation/m02-48-cell-mesh-2026-11-01.md`.
   A subsequent isolated owner-workbench browser run uploaded an authored
   144-station Choclo prism CSV through the API, bound its local-metre frame and
   hash, ran the actual M02 child, rendered the returned converged 48-cell
   result and held-out diagnostics, and verified the exported ZIP. The loopback
   QA lane was explicitly opted in and used the local gravity environment; no
   production setting or host was changed. Focused browser run: 2/2 selected
   tests pass; child receipt: 37,015 ms wall, 205,414,400-byte peak RSS,
   549,774-byte scratch, 36 withheld stations. See
   `docs/validation/m02-uploaded-prism-browser-2026-11-01.md`. This closes only
   the authored local-frame desktop/light/EN browser slice. Field-data
   admission, complete UI matrix, cross-language parity, adversarial and
   multi-owner controls, host gates, and full scientific acceptance remain
   open; all convergence verdicts remain unchanged.
6. Replay all actual noise refits and separate frozen evaluation before
   projecting their views; test unavailable/failed data and conditioning labels.
   MV-04/10.
7. Actual-data browser gate across EN/ES, light/dark, desktop/phone, keyboard,
   zoom/pan/brush, chart data/table parity, geometry/frame reactivity, stale owner
   isolation and measured drawing share. MV-08/09/11/12.
8. Convergence audit lists each requirement, named gate and factual result.
   No activation by this unit; deployment belongs to the serialized controller.

## Cross-owner inspection boundary: 2026-12-15

The uploaded-survey integration now switches from the owner who ran the M02
inverse to a second authenticated account and requests the first owner's
private inspection URL. It requires the generic 404 `not_found` response and
replaces the replay-child spawn function with a failure sentinel. The test
passes, so another owner cannot distinguish a stored result from a missing
result or cause native replay through this route. This proves one API ownership
boundary on an authored local survey; it is not multi-project, actual-host,
resource, visual, field-data or release acceptance.
