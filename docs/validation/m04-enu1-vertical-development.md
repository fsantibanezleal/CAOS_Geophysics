# Vertical refinement on the retained ENU1 development fold

The [fixed comparison](../design/features/m04-survey-inversion/enu1-vertical-development.md)
tested one vertical split on the existing ENU1 induced linear TMI survey.
The original 192-cell model was retained. The 384-cell candidate was fit
using only the 144 original training observations. Both models were scored
on the same 72 development validation observations. Beta, physical length
scales, bounds, noise SD and the physical domain stayed fixed.

| Metric | Original mesh | Vertical split |
| --- | ---: | ---: |
| Training RMS, nT | 0.57546 | 0.38828 |
| Validation RMS, nT | 3.75828 | 2.82710 |
| Validation standardized quadratic | 11299.739 | 6393.983 |
| Training data objective | 529.8483 | 241.2228 |
| Model penalty | 2.77532 | 1.94763 |
| Normalized projected KKT | 3.19e-14 | 2.51e-15 |

The split reduced validation RMS by 24.8%. The remaining RMS is 9.42 times
the declared 0.3 nT noise SD. Both models satisfy the original 1e-12 KKT
limit. Direct Choclo and production SimPEG predictions agreed within
4.93e-12 nT on the selected rows. A second replay reproduced the saved
results and checked the model identities.

## Interpretation

Vertical resolution is feasible as a development alternative on this
survey. It reduces part of the discrepancy. The remaining error is large,
and the existing spatial coverage cannot be changed retrospectively.
The validation fold was already inspected, so this result has limited
independent predictive value. No additional mesh or beta search was run.
The original production model and acceptance verdict remain unchanged.
Field qualification and fresh acceptance evidence remain open.

The runner never opens the original CSV containing outer observations.
The bounded request parser scans the complete request, including outer
tokens. Only the fit and development validation values are materialized
for numerical use. No outer score, truth file or new partition was used.

## Evidence and replay

The retained design SHA-256 is
`497c26821b81e50986ea78a2d99b6e1d8c2b779753d005e2937db072bfd43765`.
The report SHA-256 is
`41ba1daf24c00f1c101e56410670a8784f3e744f8ab1f59d401963e96fbf5386`.
The candidate model SHA-256 in little-endian binary64 is
`c5e938ce073fd86b9e6c92d7f3c0eba62753656c5a34adb330665afb2a06e1b0`.
The design records source identities and dependency versions.

Use the pinned pipeline environment with one numerical thread and a new
output directory under E:/_Temp.

```powershell
python -B scripts/evaluate_m04_enu1_vertical.py --input $enu1Directory --output E:/_Temp/m04-vertical-new
python -B scripts/evaluate_m04_enu1_vertical.py --input $enu1Directory --output E:/_Temp/m04-vertical-new --audit
```
