# SEG-Y to acoustic inversion, controlled replay

The local run used the original controlled acoustic input from
`fwi-local-acceptance-20261228/input`. Its observed float32 samples were
re-encoded into fixed-length big-endian SEG-Y in reverse shot/receiver order.
The independent starting velocity was unchanged. These are synthetic control
bytes, not a field survey. The full original, conversion and generation remain
in private external storage.

The converter reconstructed the canonical acquisition and produced byte-identical
observed samples. The CUDA solver executed both schedules with one iteration per
stage, and the replay command verified the original SEG-Y, every prepared member,
the conversion receipt and the generation's original-input hashes.

| Quantity | Full-band | Multiscale |
| --- | ---: | ---: |
| Initial fitted relative MSE | 0.0282595 | 0.0282595 |
| Final fitted relative MSE | 0.00167992 | 0.00296579 |
| Initial withheld relative MSE | 0.0724182 | 0.0724182 |
| Final withheld relative MSE | 0.00307247 | 0.00605853 |

The measured inverse wall time was 3.889 s, sampled RSS peak 1,387,487,232
bytes and CUDA allocated peak 507,812,352 bytes. This is one small controlled
run. It establishes neither a field accuracy bound nor a convergence certificate.

| Member | SHA-256 |
| --- | --- |
| Original SEG-Y control | `f19ad0aa0bcc8f94e85f3d52779cef98bc4e66013fb15662e32f39af4e591298` |
| Conversion receipt | `6c83e2cbe8399816932de4f259e39f8ba0d0c794105d5ea9db5821ef427dd9c1` |
| FWI manifest | `6e66b4d79c5aa49d7d89858af3844bf771fd1a39b8f3df7790ad92877a3708a1` |

The multiscale schedule performed worse on this control's withheld receivers.
The outcome is retained without changing the solver or selecting a new schedule.
The source signature and physical acquisition declarations are known by
construction here and require independent evidence for a real survey.
