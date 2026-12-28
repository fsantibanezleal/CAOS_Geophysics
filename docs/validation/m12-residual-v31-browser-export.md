# M12 residual-v3.1 browser ONNX conversion

The [manifest](../../data/derived/v2/models/m12-residual-v31/m12-residual-v31-browser-receipt.json)
binds the 316,153-byte ONNX file to the reviewed checkpoint, training receipt,
three source files and exporter. This is a format conversion of the
[failed residual-v3.1 experiment](m12-residual-v3.1-2026-10-25.md). It does
not reverse its held-out scientific verdict.

## Tensor contract

ONNX opset 18 accepts finite float32 `features` in NCHW order, shape
`[batch,3,16,16]`. Depth increases along the first spatial axis and x along
the second. The grid has 50 m cells over 800 m by 800 m. The graph does not
validate inputs. Callers must enforce finite values and the shape.

Let R be the fixed reference velocity at depth z, `R = 2000 + 0.35 z` m/s
with z at cell centres. Let M be the straight-ray cell-length matrix in metres,
t the measured first-arrival times in seconds, L its row sums and C its
column sums. Channels in order are

1. `(v_classical - R) / 400`, using the frozen classical recipe with
   lambda 100 for the parity cohort.
2. `-h * R**2 / 400`, where
   `h = M.T @ ((t - M @ (1/R)) / L) / C` and h is zero where C is zero.
3. `C / max(C)`.

The two float32 outputs have shape `[batch,16,16]`. `correction_m_s` is
the bounded pre-clamp correction, 250 times tanh of the encoder output.
`velocity_m_s` is the recovered classical velocity plus that correction,
clamped to 1400 through 4000 m/s. The graph does not accept raw picks or
geometry, and does not compute the classical inverse or coverage.

## Evidence and reproduction

The exporter verified the external checkpoint and receipt against pinned
SHA-256 values and checked source hashes. It reconstructed the 160 frozen
validation inputs using the recorded lambda without retraining or reselection.
CPU ONNX Runtime parity against PyTorch passed a 0.002 m/s maximum absolute
difference for both outputs. This is conversion parity on validation data.
Browser WASM execution and scientific field validity were not tested.

Run from the repository root with the scientific environment and external
run directory. The output directory must be new and outside the repository.

```powershell
python scripts/export_m12_residual_v31_browser.py --run <external-run> --output-dir <new-external-directory>
```

For the independent artifact parity test, set
`GEOPHYSICS_M12_RESIDUAL_RUN` to the verified external run and execute
`python -m pytest tests/learning/test_m12_residual_v31_browser.py`.
