# M13 browser resource measurement

The [receipt](m13-browser-resource-2026-12-30.json) measures the frozen ONNX
model on all 23 QC-valid traces in the 24-record public display subset. The
remaining record is rejected without inference. The model and manifest hashes
are checked before execution. The full held-out benchmark contains 6,000
selected traces and is not the population timed here.

| Profile | Startup | Median inference | p95 inference |
| --- | ---: | ---: | ---: |
| Desktop, 1440 × 900 | 691 ms | 82.9 ms | 92.4 ms |
| Phone emulation, 390 × 844, 4× CPU slowdown | 1,798 ms | 315.3 ms | 656.6 ms |

These are one local headless Chromium run per profile. Startup includes local
Vite module loading, model fetching and session creation. Inference excludes
fetching and rendering. The receipt samples the exposed JavaScript heap after
each trace. It does not measure the WASM allocator or total process RSS. Phone
emulation does not establish performance on a physical phone. Browser parity
and analyst-pick accuracy are separate measurements.

Reproduce from `frontend` with an absolute new output path outside the repo.
The optional `GEOPHYSICS_CHROMIUM_EXECUTABLE` selects an installed Chromium.

```text
node scripts/benchmark-phase-browser.mjs --output <absolute-new-output-path>
```
