# M04 nonlinear candidate, one development fold

The [source-pinned bridge](../../data-pipeline/magnetic_exact_candidate.py)
connects the exact-total Gaussian objective and SimPEG regularizer to the
existing bounded physical nonlinear candidate. It accepts only development L2 folds
and frozen beta values. It verifies the tracked source inventory, vendor source
hashes and package versions before constructing the forward operator. The
candidate binding is diagnostic. It has no production or method approval.

One run used the retained authored S2-A exact-total request, fold 0, beta 1,
144 fitting rows and 528 parameters. The unchanged 120-second and 805,306,368-byte
budgets were declared. The solver stopped **nonconverged** with `cg_cap` after
7 iterations. Its normalized KKT was 0.2847464. This fails the terminal criterion.
The objective at the last retained state was 18,522.7503. No validation or outer
score was computed. The reported budget is not measured peak memory.

| Identity | SHA-256 |
| --- | --- |
| Request | `1cd4856c59b9b3b680ee83be1e024dd4a06cd9c43799028fc3ba055bf6aa7e7a` |
| Geometry seal | `51fad02e17b923cec5ee181b1d299c4a1855f822e0df6b79557d9d594fd69eb3` |
| Candidate pins | `a5651256216410e9e242d0ed94264f6b856af325827409e927d27d5e05e48cf3` |
| Objective | `ac71953d0bde6efe42244027b9ece6d6e1dd3f89a1c7f5df2a30f33596dcc3f7` |
| Receipt | `8dacee6db6283c32e218edab4e935dddb098aa0830f1c2b6e148d2b901803895` |

The receipt is retained at `E:/_Temp/m04-exact-candidate-20261230-fold0.json`.
It contains model and trace hashes. Seven focused pin and policy tests passed.
Reproduce with one numerical thread and a fresh output path.

```powershell
python -B scripts/run_m04_exact_candidate.py --request tests/fixtures/magnetic_survey/generated/requests/S2-A-exact_total_anomaly_nT.json --request-sha256 1cd4856c59b9b3b680ee83be1e024dd4a06cd9c43799028fc3ba055bf6aa7e7a --fold 0 --beta 1 --output E:/_Temp/m04-exact-candidate-new.json
```

## Remaining acceptance path

The native nonlinear candidate's CG count/residual guard refused this solve.
Investigate a source-bound preconditioning improvement under the existing
stopping and resource rules, then rerun only the failed development fold.
The [ENU1 linear development result](m04-enu1-vertical-development.md) separately
shows that certified stationarity does not eliminate predictive discrepancy.
Exact-total physics is appropriate only for genuinely declared exact-total data.
Nonzero survey acceptance still requires the frozen selection and independent
predictive gates, eligible field metadata and a qualified runtime. No sealed
holdout was used for tuning here.
