# M13 browser resource measurement

The [receipt](m13-browser-resource-2026-12-30.json) measures the frozen ONNX
model on all 23 QC-valid traces in the 24-record public display subset. The
remaining record is rejected without inference. The model and manifest hashes
are checked before execution. The full held-out benchmark contains 6,000
selected traces and is not the population timed here.

| Profile | Startup | Median inference | p95 inference |
| --- | ---: | ---: | ---: |
| Desktop, 1440 × 900 | 928 ms | 102.6 ms | 142.4 ms |
| Phone emulation, 390 × 844, 4× CPU slowdown | 1,386 ms | 207.6 ms | 301.5 ms |

These are one local headless Chromium run per profile. Startup includes local
Vite module loading, model fetching and session creation. Inference excludes
fetching and rendering. The receipt samples the exposed JavaScript heap after
each trace. It does not measure the WASM allocator. Optional 50 ms process-tree
sampling measured peak summed RSS of 461,107,200 bytes on desktop and
477,712,384 bytes with phone emulation. Summed RSS can count shared pages more
than once and includes the browser baseline. It is not an exact allocation
high-water mark. Phone
emulation does not establish performance on a physical phone. Browser parity
and analyst-pick accuracy are separate measurements.

Reproduce from `frontend` with an absolute new output path outside the repo.
The optional `GEOPHYSICS_CHROMIUM_EXECUTABLE` selects an installed Chromium.

```text
node scripts/benchmark-phase-browser.mjs --output <absolute-new-output-path>
```

Set `GEOPHYSICS_PROFILE_PYTHON` to an existing Python executable with `psutil`
to include process-tree RSS sampling.
