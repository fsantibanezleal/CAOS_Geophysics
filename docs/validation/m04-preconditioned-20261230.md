# M04 fixed initial Gauss–Newton preconditioning

The [source-bound diagnostic](../../data-pipeline/magnetic_exact_preconditioned.py)
uses the same exact-total objective, fit partition and original limits as the
[previous candidate](m04-exact-candidate-20261230.md). The preconditioner is the
initial Gauss–Newton matrix, including the declared regularizer. Each free face
uses a Cholesky solve of its principal submatrix. The factor is reused while
the face is unchanged. The native SimPEG CG and line search remain in use,
with the existing residual guard and normalized KKT tolerance of 1e-8.
The matrix is fixed throughout the solve. The adapter does not grant method
acceptance or production authority.

The [retained receipt](m04-preconditioned-fold0-20261230.json) records one
development fit on S2-A, fold 0, beta 1, with 144 fit rows and 528 parameters.
The original candidate stopped at CG after 7 iterations. The new candidate
reached the 250-iteration cap without a CG guard failure. Its largest recorded
CG count was 6. The terminal objective was 747.2593152 and normalized KKT was
0.00718465, so the result remains **nonconverged**. This is numerical progress
on the fit objective, not predictive or field acceptance. No validation or
outer score was computed.

The declared wall cap was 120 seconds and the resource cap was 805,306,368
bytes. The conservative allocation estimate was 52,076,544 bytes, including
21,762,048 bytes for preconditioning. This is an estimate, not measured RSS.
The receipt retains scalar traces and hashes for the model and full trace.

| Identity | SHA-256 |
| --- | --- |
| Request | `1cd4856c59b9b3b680ee83be1e024dd4a06cd9c43799028fc3ba055bf6aa7e7a` |
| Geometry seal | `51fad02e17b923cec5ee181b1d299c4a1855f822e0df6b79557d9d594fd69eb3` |
| [Pins](../design/features/m04-survey-inversion/exact-preconditioned-pins.json) | `9d94ee121f987644ded83c351fd57613bc081b481d824282eca80d2864dab292` |
| Objective | `527334bc6afa6bf7feb32201be001b981c613acfbdfecfdb1ec68abee8e2259e` |
| Receipt | `53ef03e7ac59e6c4cb116aea9ed5e5448f29547318090876b6bf34645cdd167b` |
| Initial metric | `44824a7eae537e626b27fba0a5f509d3c287ffbe0d146cb6f4a5643b21d7d0b6` |

Three focused tests passed for source pins, principal-face solves and cache
behavior, and workspace bounds. To reproduce in the pinned environment, use
one numerical thread and a new output path.

```powershell
python -B scripts/run_m04_preconditioned.py --request tests/fixtures/magnetic_survey/generated/requests/S2-A-exact_total_anomaly_nT.json --request-sha256 1cd4856c59b9b3b680ee83be1e024dd4a06cd9c43799028fc3ba055bf6aa7e7a --fold 0 --beta 1 --output E:/_Temp/m04-preconditioned-new.json
```

The remaining numerical gate is terminal stationarity within the original
caps. No cap or tolerance was relaxed. Independent predictive and eligible
field gates remain separate and untested by this run.
