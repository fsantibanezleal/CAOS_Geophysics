# M04 fresh acquisition diagnostic, 2026-12-29

The frozen [v2 protocol](../design/features/m04-survey-inversion/fresh-acquisition-protocol-v2.md)
ran once on a new authored synthetic acquisition. It used 120 training
observations and 24 withheld observations on two complete lines, direct Choclo
truth, the production SimPEG induced kernel, and an independent bounded BVLS
diagnostic. Noise SD was 0.2 nT; the practical screen was 0.6 nT withheld RMS.
All three projected-gradient certificates passed. No S2 observations or
results were read by the diagnostic.

| Case | Training RMS (nT) | Withheld RMS (nT) | Withheld / SD | Screen |
| --- | ---: | ---: | ---: | --- |
| Correct induced | 0.186400 | 0.231634 | 1.15817 | within |
| Added nonparallel remanence | 4.306754 | 3.943749 | 19.71875 | exceeds |
| Incorrect declared field | 42.298911 | 20.735984 | 103.67992 | exceeds |

The matched positive passed and both negative cases exceeded the screen.
This shows sensitivity to these specific assumption violations in this
synthetic geometry. It does not identify the cause of the sealed S2 failure,
prove a field acquisition is induced, establish uniqueness or validate the
production regularized solver. The 3 SD screen is not a statistical test.
No independently qualified field acquisition was established. The existing
Frenchman Flat inventory remains ineligible for this field inversion gate.

V1 was inconclusive: the truth generator used a downward coordinate convention
with upward Choclo magnetization. Its positive withheld RMS was 70.926209 nT;
all screens were inconclusive. The correction and fresh v2 design were committed
before the second run. The independent far field dipole test checks ENU signs.
The historical S2 generator also warrants a separate convention review; no S2
receipts or data were changed or used for tuning.

External write-once receipt file SHA-256 values:

| Generation | design.json | result.json |
| --- | --- | --- |
| v1 | `454afaa083065a47dc282e9a67d480f6d6642c9fdd82f74b45fa2c6cb45a46dc` | `7a77b33e5a72a33f9e15a12f41550e5036a0f38e83e9c71ff9b8ffd6449c2d3c` |
| v2 | `6078bf6e9808fb2a10a3cc0f328a842359e1eb795ae14c163518dcaa59e7698e` | `314c6f06b0da8fa5188d967559595cdc910978f7cde0179a3ff0f2357d6dcdc` |

Files are retained in `E:/_Temp/geophysics-m04-fresh-20261229-v1/` and
`E:/_Temp/geophysics-m04-fresh-20261229-v2/`. The v1 code is at `ee21f2c3`;
v2 is at `6b4121e0`. Four focused protocol tests passed. Field acceptance,
production solver acceptance and online admission remain open.
