# M12 independent slowness blend v1

The [predeclared protocol](../design/features/velocity-physics-refinement/independent-slowness-blend-v1.md)
and executable were committed before calibration and validation. The frozen
matched-training checkpoint was used without training. Calibration selected
alpha `0.9034551422423553` on 64 new realizations. Validation then used 320
separate realizations without adjusting alpha.

## Result

The joint criterion **failed**. Ratios below one favor the blend.

| Cohort | n | Velocity | Clean time | Observed time |
| --- | ---: | ---: | ---: | ---: |
| ID | 64 | 0.897950 | 0.876917 | 0.967246 |
| Family shift | 64 | 0.981116 | 0.989269 | 0.995866 |
| Acquisition shift | 64 | 0.895192 | 0.874569 | 0.956736 |
| Joint shift | 128 | 0.983422 | 0.996741 | 1.001815 |

Joint paired 95% intervals were 0.978233–0.987956 for velocity and
0.981926–1.011146 for clean time. The clean-time interval includes one and
observed-time fit worsened. The joint salt family also worsened clean time
(1.064858) and observed time (1.066832). No scientific superiority is claimed.
These intervals condition on the frozen model and do not include training
uncertainty. The families and layouts were known, and no field data were used.

## Evidence

The [freeze](receipts/m12-slowness-blend-v1-freeze.json) has SHA-256
`e46da5ef67230524b4eea47616edf32af6750938fb3347c3d4381200ad023673`.
The [validation report](receipts/m12-slowness-blend-v1-validation.json) is
canonicalized to LF JSON and has SHA-256
`bb1b7542fbe14acdaea2f5736de5f93acc72ef642e97ee85e0862867c694ccdc`.
It includes all cohort and family summaries for classical, frozen learned and
blend methods. Three focused tests passed. Original sealed results and source
files remain unchanged.

To reproduce, supply the existing frozen matched-training study directory.
Use a new external filename for calibration and compare its hash with the
committed freeze before validation.

```powershell
python -B scripts/run_m12_slowness_blend.py calibrate --study STUDY_DIR --freeze NEW_FREEZE_PATH
python -B scripts/run_m12_slowness_blend.py validate --study STUDY_DIR --freeze NEW_FREEZE_PATH --freeze-sha256 e46da5ef67230524b4eea47616edf32af6750938fb3347c3d4381200ad023673
```

Reproduction is a replay of this now-observed validation, not fresh evidence.
