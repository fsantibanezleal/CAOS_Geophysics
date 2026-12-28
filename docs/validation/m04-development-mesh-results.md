# M04 development residuals and mesh experiment

The [residual diagnostic](../../scripts/diagnose_m04_development_residuals.py)
replayed the pinned ENU1 fold using 144 fit and 72 development validation
observations. Fit RMS was 0.57546 nT. Validation RMS was 3.75828 nT with
mean observed minus predicted of 1.99263 nT. Validation line RMS ranged from
0.89 to 5.46 nT. The residual and prediction correlation was −0.504 on
validation. Height and line effects can be confounded in this acquisition.
The receipt SHA-256 is
`b85186528385fb1ce5397824cb85b300c34058c70ca4549a6affa7c39c6b44a6`.

The [predeclared mesh experiment](../design/features/m04-survey-inversion/development-mesh-diagnostic.md)
used new off-grid bodies, a new field and seed 826471. All three fits used
160 training and 80 development validation observations, beta 1, the same
physical length scales and unchanged bounds. The independent Choclo
Jacobian and face penalty were solved with bounded least squares.

| Mesh | Train RMS nT | Validation RMS nT | Clean validation RMS nT | Normalized KKT |
| --- | ---: | ---: | ---: | ---: |
| 192 cells | 0.27940 | 0.93761 | 0.83623 | 7.30e-15 |
| 384 cells, vertical split | 0.23357 | 0.71480 | 0.59127 | 2.57e-15 |
| 768 cells, horizontal split | 0.15074 | 6.19099 | 6.14409 | 1.09e-15 |

All three corrected fits satisfy the original 1e-12 KKT limit. Vertical
refinement reduced validation RMS by 23.8% in this control. Horizontal
refinement reduced training error and substantially worsened validation.
The vertical result remains 2.38 times the 0.3 nT noise SD. These results
support further investigation of vertical resolution and sampling. They
do not establish a generally better mesh or identify the sole cause of
the original ENU1 discrepancy.

The first run reported two KKT failures. BVLS returned active bounds with
roundoff above zero. The corrected run restores only solver-declared active
bounds within 1e-12 q and rechecks the original gradient. The largest
projection was 1.11e-16 q. The first run remains retained.

An [independent audit](../../scripts/audit_m04_development_mesh.py) verified
the saved source, observations and models, then reproduced the validation
scores through the production SimPEG forward operator. Maximum difference
from the direct Choclo predictions was 2.32e-12 nT. The horizontal result
reached 11.225 nT RMS on validation line 11. Sampling and model flexibility
are plausible contributors that need further controlled experiments.

## Reproduction

Use the pinned pipeline environment with one numerical thread. Choose a
new output directory under E:/_Temp.

```powershell
python -B scripts/experiment_m04_development_mesh.py --output E:/_Temp/m04-mesh-new
```

The audit pins the retained version 2 run. Its design and report hashes are
`ff7145e239521406618fd87307bd6c8f276bc38410aa9cb09805a219109c9d1a` and
`d5bfa580ddaa8da3146af2d931775bb0f7ded522904160783467a6a793934da1`.
The audit receipt SHA-256 is
`9c15e4c63be9a03d165da72bba074334dd737a49dd882f5c24453be3472d07f5`.
The receipt records dependency versions and source hashes. Timing in a new
run can change the report hash. The audit can be repeated with
`--input` pointing to the retained version 2 directory and `--output`
pointing to a new file under E:/_Temp.

No sealed outer values were scored or used to choose a model. No production
mesh, threshold, solver policy or field eligibility was changed. M04 and
R-008 acceptance remain open.
