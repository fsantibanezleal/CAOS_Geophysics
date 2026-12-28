# SEG-Y trace quality control

The local reader supports big-endian revision 1 fixed-length traces without
extended textual headers. It accepts signed 16/32/8-bit integers and IEEE
float32 (format codes 3/2/8/5). IBM float, variable-length traces, other
coordinate units and revision 2 require a separate reader. The source must
declare metre measurement and length coordinates, and each trace must match
the supplied coordinate scalar and binary sampling. The reader verifies the
full original SHA-256, checks finite samples and rejects duplicate source/receiver
pairs. It retains trace IDs, scaled source/receiver positions and amplitude
range/RMS. It does not infer amplitude calibration, shot timing or geology.

Run with source-specific declarations and a fresh output path outside the repo.

```powershell
python -B scripts/inspect_segy_profile.py E:/_Datos/survey.sgy --sha256 <sha256> --sources 2 --receivers 12 --interval-us 1000 --samples 500 --coordinate-scalar -100 --output E:/_Datos/survey-qc.json
```

A QC receipt does not establish field suitability or authorize inversion.
The output can disclose acquisition geometry. Keep it in the same private
custody as the source. Only the source file is read; existing outputs are
never overwritten.

## Preparing an eligible acoustic inversion

The separate `scripts/prepare_segy_fwi.py` command converts only the exact
canonical three-shot, 20- or 40-receiver line used by the acoustic solver.
It requires IEEE float32, 500 µs sampling, 512–3200 samples, source x positions
300/800/1275 m and the solver's exact receiver positions, all at y=0 in the
declared local frame. Trace order is reconstructed from coordinates. The
converter preserves float32 samples and writes a byte-bound conversion receipt
alongside a separately reopened input directory. It does not run inversion.

SEG-Y horizontal coordinates cannot establish source/receiver depth, source
wavelet or amplitude calibration. Confirm the three flags only after checking
independent acquisition and calibration records. Supply an independent
float32-le initial velocity grid [96,128] in m/s. Arbitrary field surveys,
unknown source signatures and uncalibrated pressure data are not supported.
The original and all outputs must remain outside Git checkouts.

```powershell
python -B scripts/prepare_segy_fwi.py E:/_Datos/line.sgy --sha256 <sha256> --initial E:/_Datos/initial.f32 --output E:/_Datos/prepared-line --id line --citation "Survey citation" --rights owner-permitted --scope owner-provided --receivers 20 --samples 768 --coordinate-scalar -100 --confirm-depth-75m --confirm-deepwave-amplitude --confirm-ricker-wavelet --frequency-hz 8 --beta 0.01 --iterations-per-stage 10
python -B scripts/process_fwi.py --input E:/_Datos/prepared-line/input --output E:/_Datos/line-result --device cuda
python -B scripts/verify_segy_fwi.py E:/_Datos/line.sgy E:/_Datos/prepared-line --generation E:/_Datos/line-result
```

Use `process_fwi.py` only with the required numerical environment and an
available requested device. The output is a finite-budget fit, without a
recovered-geology accuracy claim.

The replay command checks the source again, reconstructs the trace ordering,
compares all prepared bytes and the conversion receipt, and optionally verifies
the completed generation's original-input hashes. This verifies lineage and
storage consistency. It does not independently verify the acoustic physics or
the operator's calibration declarations.

## Browser-local trace inspection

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

### Focused verification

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
Spanish dark phone layouts, including a rejected hash. It checks linked selection,
rendering and absence of non-GET requests. This does not establish field
validation or production deployment.

Set `SEGY_QC_SCREENSHOT` to an E: path to capture the dark phone geometry plot.
Canvas colors and fonts use the shared shell tokens. The plots resize their
coordinate space for narrow screens to retain readable labels.

The focused run passed 5 Vitest cases and TypeScript checking. The headless
loopback browser check passed English at 1440 px and Spanish at 390 px. It
verified rendered canvases, selected sample readout, rejected hash and no
non-GET requests. The synthetic byte controls cover all four supported formats.
