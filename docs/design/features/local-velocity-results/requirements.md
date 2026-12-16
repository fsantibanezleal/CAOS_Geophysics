# Local straight-ray velocity result inspection

This is a separate public local-file channel for the actual velocity user-data
producer, not a project upload, server job, inverse or training implementation.

LVR-01 WHEN a result.json and manifest.json are selected, THE reader SHALL
check finite byte metadata before reading, strict UTF8/JSON depth/node/duplicate
keys, exact result SHA/length, closed v1/v2 schema, dimensions, units and identities.
Gate: frontend/src/test/velocity-local.test.ts malformed and hash controls.

LVR-02 IF validation or the selection lifetime changes, THEN THE view SHALL
discard that read, retain the last admitted result and label rejection; THE
channel SHALL make no API writes and require no account. Gate:
frontend/e2e/local-velocity-results.spec.ts public open/reject/reselect controls.

LVR-03 THE instrument SHALL link original ray IDs/endpoint geometry/declared
sigma, observed/final predicted/signed and standardized residuals, velocity
and path-length coverage on the explicit16x16,50m,positive-depth-down grid.
Gate: velocity-local.test.ts exact selected values and actual browser downloads.

LVR-04 WHERE a learned result exists, THE selector SHALL show its actual returned
model, checkpoint protocol/hash and domain flags, retaining the frozen negative
matched benchmark and all false field/heldout/online claims. Missing learned
arrays SHALL not be substituted with classical values. Gate: the same named
unit/browser gates with actual original and physics-v2 producer generations.

LVR-05 THE view SHALL distinguish byte binding and scalar consistency from
independent ray-operator/optimizer replay, coverage from uncertainty, a v2
bounded-QP result from a historical v1 solve-then-clip result, and
cell/bilinear predictions from field truth. It SHALL display producer-declared
KKT diagnostics without implying that the browser replayed them. Gate:
velocity-local.test.ts false claims/metric/residual controls and browser
label/export assertions. The producer verify_generation remains the physics gate.

LVR-06 THE adapter SHALL reuse existing shared-shell/workbench/Heatmap/Plot
components, EN/ES, light/dark, physical readouts, pointer/keyboard controls and
local exact inspection export at1280x800,1600x900,2560x1440,390x844. Gate:
local-velocity-results.spec.ts complete viewport matrix; full Vitest/TypeScript/
build/content/artifact/phase/single-origin gates. No styles, course or engine edits.

## Machine-readable acceptance requirements

| ID | SHALL statement | gate |
|---|---|---|
| LVR-01 | WHEN result and manifest files are selected, THE reader SHALL reject invalid byte envelopes, malformed or duplicate-key JSON, hash/length mismatches, unknown fields, invalid physical values, and inconsistent scalar identities before admitting a result. | `frontend/src/test/velocity-local.test.ts::adversarial: invalid envelopes, bytes, hashes and closed schemas fail admission` |
| LVR-02 | IF a read completes after the file selection changes, THEN THE view SHALL discard the stale read, preserve the last admitted result, and show a rejection without account access or API writes. | `frontend/e2e/local-velocity-results.spec.ts::adversarial: changing local selection discards delayed byte completion without replacing the view` |
| LVR-03 | THE instrument SHALL keep ray identifiers, endpoints, observations, uncertainty, predictions, signed residuals and grid cells aligned to the admitted original row and declared axes. | `frontend/src/test/velocity-local.test.ts::adversarial: duplicate ray identity and inconsistent observed residual are refused` |
| LVR-04 | WHERE learned arrays are absent or a checkpoint/domain claim is invalid, THE selector SHALL refuse that model and SHALL NOT substitute classical arrays or imply held-out, field or online validation. | `frontend/src/test/velocity-local.test.ts::adversarial: an absent learned array is never replaced by the classical model` |
| LVR-05 | THE view SHALL reject false field, held-out or online claims and out-of-tolerance v2 KKT values, and SHALL keep v1 clipped and v2 bounded-QP results explicitly distinct without claiming browser physics replay. | `frontend/src/test/velocity-local.test.ts::adversarial: producer claims cannot upgrade scalar binding to field or online acceptance` |
| LVR-06 | THE public instrument SHALL preserve usable linked scientific views, keyboard navigation and no horizontal overflow at the declared desktop and phone sizes in both languages and themes. | `frontend/e2e/local-velocity-results.spec.ts::adversarial: six local views stay usable in EN/ES light/dark across four viewports` |
