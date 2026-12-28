# M08 browser matched-input comparison

The phase picker now computes the fixed M08 trailing squared-energy STA/LTA
operator on the same selected trace supplied to M13. It displays the ratio,
threshold and provisional P/S crossings alongside the learned scores and picks.
M08 does not use analyst labels to choose crossings. The first two sufficiently
separated crossings are provisional phase assignments and can be incorrect.

The native Python reference generator verifies the waveform SHA-256 before
computing the picks and sampled characteristic. A focused Vitest run matched
both picks and sampled ratios on all 23 QC-valid preselected STEAD traces.
The QC-rejected 24th trace is excluded. The production Vite build and focused
Playwright phase-picker suite passed 2 tests, including the unsupported-input
case. This is bounded implementation parity, not independent phase accuracy or
full product release acceptance.

From the repository root, run `python -B scripts/check_m08_browser_reference.py`.
From `frontend`, run `npx vitest run src/test/phase-classical.test.ts` and the
phase-picker Playwright configuration against a production preview. Set
`CAOS_PHASE_QA_DIR` to an E-drive directory for browser reports and
`GEOPHYSICS_CHROMIUM_EXECUTABLE` when using an existing Chromium executable.
