# Local SEG-Y trace QC

Open **App**, then **Inspect local SEG-Y traces**, or use
`/app?instrument=segy-qc`. Supply the original file, its independently declared
SHA-256, unique source and receiver counts, sample interval in microseconds,
samples per trace and coordinate scalar. The browser verifies and scans the
original bytes in a worker. Selecting a trace updates the geometry, statistics
and full-sample waveform. The sample control reports the original value and
time relative to the start of the trace. No file is uploaded or persisted.

The supported subset matches `data-pipeline/segy_profile_qc.py` at `8729df9f`.
It requires big-endian revision 1, fixed-length traces, no extended textual
headers, metre coordinates and one explicit nonzero scalar. Formats 2, 3, 5 and
8 are supported. Files are limited to 200 MiB and 100,000 traces. Nonfinite
samples, duplicate source and receiver coordinate pairs, inconsistent headers,
wrong declarations and hash mismatches are rejected. IBM float, other revisions
and coordinate units are unsupported. Amplitude calibration, shot timing and
geology are not inferred. QC does not establish inversion eligibility or truth.

## Focused verification

The fixture generator uses the Python reader to produce reference receipts for
all four encodings. Run it with a scratch directory outside the checkout and a
fresh output path, then compare its output with the committed fixture.

```powershell
python -B frontend/scripts/generate-segy-qc-fixtures.py --scratch E:/_Temp --output E:/_Temp/segy-qc-reference.json
```

From `frontend`, run `node node_modules/vitest/vitest.mjs run src/test/segy-trace-qc.test.ts`
and `node node_modules/typescript/bin/tsc --noEmit`.
For the focused local browser check, start Vite on loopback and set
`SEGY_QC_ORIGIN` to its origin before running
`node scripts/check-segy-qc-browser.mjs`. Set `TEMP`, `TMP`,
`CAOS_VITE_CACHE_DIR` and `PLAYWRIGHT_BROWSERS_PATH` to appropriate E: locations.
The browser check uses the synthetic byte fixture in English desktop and
Spanish phone layouts, including a rejected hash. It checks linked selection,
rendering and absence of non-GET requests. This does not establish field
validation or production deployment.

The focused run passed 5 Vitest cases and TypeScript checking. The headless
loopback browser check passed English at 1440 px and Spanish at 390 px. It
verified rendered canvases, selected sample readout, rejected hash and no
non-GET requests. The synthetic byte controls cover all four supported formats.
