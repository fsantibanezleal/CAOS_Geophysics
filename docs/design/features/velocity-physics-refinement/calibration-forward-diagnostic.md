# Calibration-only forward diagnostic

The frozen `velocity_validation.score` uses the observed noisy picks for its
historically named oracle-time metric. Preserve that metric and all receipts.
For a separate diagnostic, evaluate the frozen epoch-15 model and lambda-100
classical inverse on the original 160 calibration realizations only. No test
cohort is generated or read, and no parameter or threshold is selected.

For the matched quadrature matrix Q, define clean time as Q / velocity,
observed time as clean plus noise, and prediction as Q / estimated velocity.
Report per-realization RMSE averaged across realizations for clean time,
observed time and velocity. In milliseconds, let e be prediction minus observed
and n be observed minus clean. Check that mean((e+n)^2) equals
mean(e^2) + mean(n^2) + 2 mean(e n). This separates fitting noise from
recovering the known synthetic forward response. Report every calibration
family. Clean times are unavailable for field data.

This diagnostic does not revise the original selection rule, score, or sealed
test verdict. Calibration was used for model selection, so it cannot establish
independent generalization. A new independently frozen cohort would be needed
for a new scientific acceptance claim.

## Frozen calibration result

The source-bound CPU replay produced the following mean per-realization RMSEs.

| Cohort | Classical clean ms | Learned clean ms | Classical observed ms | Learned observed ms |
| --- | ---: | ---: | ---: | ---: |
| All 160 | 0.614127 | 0.542970 | 0.733764 | 0.713723 |
| Dipping, 53 | 0.682768 | 0.545130 | 0.789024 | 0.714880 |
| Layered, 54 | 0.591027 | 0.529278 | 0.716903 | 0.695143 |
| Lens, 53 | 0.569022 | 0.554761 | 0.695684 | 0.731496 |

Mean velocity RMSE was 14.3057 m/s classical and 12.7528 m/s learned.
The clean-time ratio was 0.884134 and the observed-time ratio 0.972687.
The lens family illustrates why the two quantities cannot be interchanged.
The diagnostic uses the checkpoint and source identities pinned in the script
and the calibration manifest `2ac26af40093c25ed1a2ca9b61db7c0dd3a298521e9340bdd671c1ff047e4d30`.

Run `python -B scripts/analyze_m12_calibration_forward.py STUDY_DIR` with the
frozen matched-training directory. This does not read `result.json` or generate
any held-out cohort.
