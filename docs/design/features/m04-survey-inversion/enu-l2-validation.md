# ENU1 production L2 fold validation

The [harness](../../../../scripts/run_m04_enu_l2_validation.py) runs one
predeclared production L2 fit on the ENU1 induced linear TMI acquisition.
The fixed settings are development fold `0`, dimensionless beta `1.0` and a
production wall budget of `120` seconds. No beta search or model selection is
performed. The [generator](enu-acquisitions-v1.md) supplies separate request,
original CSV and truth files. The harness never reads the truth for fitting or
scoring.

The production reader validates the complete request syntax and hashes.
Numerical likelihood arrays are materialized only for the sealed fit rows or
the development validation rows. Outer row identities are checked for overlap.
No outer observations are scored. The production fold scorer is called only
after the fit identity, terminal certificate and projected KKT check pass.
The zero model uses the same validation rows and declared noise. The report
includes RMS, standardized quadratic misfit, noise SD and the RMS ratio to
zero. The report retains the source inventory, allocation, terminal audits,
conditioning diagnostics and model hash when available. A failed fit is
recorded without a validation score.

Use the pinned pipeline environment with numerical threads set to one and
temporary caches under `E:/_Temp`.

```powershell
python -B scripts/run_m04_enu_l2_validation.py --output E:/_Temp/m04-enu1-l2-new
```

The output directory must be new. The intent is written before fitting and
the report is written once. A failed or interrupted run is preserved. This
single synthetic development fold does not establish field validity, outer
predictive performance, candidate selection or acceptance of the full method.
