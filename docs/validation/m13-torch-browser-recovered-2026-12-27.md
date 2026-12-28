# M13 PyTorch and browser execution comparison

The frozen public STEAD display subset was evaluated using the native
`PhaseUNet` PyTorch architecture and the production browser WASM runtime.
The original checkpoint was not located in the targeted Geophysics data/model
locations. Parameters were recovered from the hash-pinned ONNX export, including
the learned GroupNorm affine tensors. This provides independent execution of
the architecture, with shared exported parameters. It does **not** independently
verify the original checkpoint or establish independent scientific accuracy.

The 24 preselected records were retained. The 23 QC-valid real traces were
compared sample by sample and the one QC-rejected record was not inferred.
The maximum absolute N/P/S probability difference was
`0.000004559755325317383` against `0.001` tolerance. Maximum P/S argmax
displacement was zero samples. All pick and abstention comparisons passed the
one-sample gate. The browser loaded the actual Vite public directory. Mean
local inference time was 120.33 ms per trace, a single-run observation.

The model SHA-256 is
`4e5962ed0a9037e545991c218ae770ae7aff2c01f1e6a919c338705780ce5f4c`.
The finalized manifest SHA-256 is
`ef20c5466113ca283872e70b11954ca99f6ba5b30da5c3d0192b5dfd09673ca7`.
The architecture source SHA-256 is
`9a9f8b7db70831cdf1a17051b19250a5c16ac420cf68a0377254a2ccaeb49791`.
The original checkpoint identity recorded by the manifest is
`90765889d05093356aae2e193bab6bf3a8122744510ccd7f125f5215763d1f09`.
That identity was not verified against a local checkpoint in this run.

## Reproduce

Use an existing Python environment with PyTorch, ONNX and NumPy, and the
frontend's installed Playwright Chromium. Set `CAOS_TEMP_ROOT`, `TEMP`, `TMP`
and `PLAYWRIGHT_BROWSERS_PATH` to appropriate E-drive locations. Choose a new
private output directory outside the repository. From the repository root,
replace `ORACLE_DIR` with that absolute directory.

```powershell
python -B scripts/prepare_stead_torch_oracle.py --recover-onnx --output ORACLE_DIR
Set-Location frontend
node scripts/verify-phase-browser-parity.mjs --oracle ORACLE_DIR --assets public/data/phase/stead --served
```

If the original frozen checkpoint becomes available, use `--checkpoint PATH`
instead of `--recover-onnx`. The script checks its pinned SHA-256 and model
source identity before inference. Oracle arrays remain private and are never
served to the browser. The two recovered oracle generations were byte-identical
across all 24 files. Three focused tests passed, covering a synthetic execution
control, altered normalization and an unpinned manifest.

This comparison does not score analyst accuracy or replace the matched-input
M08/M13 benchmark. The existing benchmark and canonical checkpoint were left
unchanged. It does not establish full-population browser parity or release
acceptance.
