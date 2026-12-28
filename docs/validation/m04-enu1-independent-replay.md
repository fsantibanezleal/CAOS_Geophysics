# Independent replay of the ENU1 development fold

The retained ENU1 induced linear TMI fold 0 was replayed using direct Choclo
prism fields and an independently assembled volume and active face penalty.
The [replay](../../scripts/replay_m04_enu1_l2.py) checks the exact retained
request, original CSV, model, intent and report hashes before calculation.
It reconstructs x-fast cell bounds from the declared mesh and uses the
original geometry seal. It reads only the fit and development validation
values into numerical arrays. The bounded parser scans the complete request
including outer tokens. No outer score or new fit is produced.

| Quantity | Independent result |
| --- | ---: |
| Fit observations | 144 |
| Validation observations | 72 |
| Data objective | 529.8483261244 |
| Model objective | 2.7753202657 |
| Normalized projected KKT | 3.19e-14 |
| Validation RMS | 3.7582806444 nT |
| Validation standardized quadratic | 11299.7387214783 |

All five replay checks passed. The projected KKT check uses the original
M04 L2 terminal limit of 1e-12. The independent objective and validation
comparisons use relative tolerance 1e-6 and small absolute tolerances
specified in the script. The model penalty uses relative tolerance 1e-9.
These are numerical replay tolerances. The scientific noise SD remains
0.3 nT and the validation RMS remains about 12.53 times that value.

The retained replay receipt is in external temporary storage with SHA-256
`1a76bae0a42120761e2d3714069e6f497200f0337c12ae6342f6b8b53980a93a`.
It records the replay source hash, library versions and all source identities.
The correct SHA-256 of the original report is
`f7d13293b4e21e337cfd33c27a87037d8c89c0739480a3f4861dcfadc6a6ada3`.
The earlier fold note has been corrected to match the retained file.

With the pinned pipeline environment and numerical threads set to one, run
the following using the retained input directory and a new output file.

```powershell
python -B scripts/replay_m04_enu1_l2.py --input $inputDirectory --output E:/_Temp/enu1-replay-new.json
```

This establishes numerical agreement for one synthetic development fold.
The predictive discrepancy remains. Field qualification, independent outer
performance and full M04 and R-008 acceptance remain open.
