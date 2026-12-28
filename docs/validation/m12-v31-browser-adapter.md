# M12 v3.1 local adapter

The optional browser workflow accepts the same first-arrival JSON or mapped CSV
as the weighted classical inversion. It also computes the frozen v3.1 study's
unweighted comparator with assumed 0.01 s errors, lambda 100, and post-solve
slowness clipping. This comparator is independent of the user-selected lambda
and declared uncertainties. The distinction matters when comparing results.

The three float32 channels are the comparator velocity minus the depth reference
divided by 400 m/s, the corrected ray backprojection, and normalized geometric
coverage. The pinned ONNX graph returns velocity and correction. The browser
uses velocity to project the slowness correction onto the intersection of the
physical box and the nullspace of the original straight-ray operator. It checks
the original ray constraints and exports the comparator, network result,
projected result and identities. The calculation runs in a Web Worker using
single-threaded WebAssembly and does not upload the survey.

The [conversion receipt](../../data/derived/v2/models/m12-residual-v31/m12-residual-v31-browser-receipt.json)
records the source checkpoint and 160-record PyTorch/ONNX parity. The independent
[NumPy controls](../../frontend/src/test/velocity-v31-controls.json) exercise
smooth and clipped cases. Regenerate them with
`python scripts/build_m12_v31_browser_controls.py` using NumPy and SciPy.
The browser adapter tests compare the complete comparator grid and selected
feature entries. The Playwright test exercises actual WASM inference and export.

The original residual network failed its frozen held-out comparator. The
[separate box study](m12-box-projection-1.md) concerns synthetic data and did
not outperform clip-after-projection on its joint cohort. It establishes no
field accuracy or superiority of this browser implementation.
