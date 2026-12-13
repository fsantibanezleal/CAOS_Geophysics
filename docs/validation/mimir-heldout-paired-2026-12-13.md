# MIMIR-TGV² and pinned classical control: held-out comparison

**Status:** descriptive paired analysis; not product M12 acceptance or field validation.

All comparisons use identical benchmark/seed IDs, held-out source-group sizes, synthetic observations, and an independent FMM test operator. Five seeds per benchmark make the bootstrap intervals descriptive and imprecise; they are not significance tests. The MIMIR straight-ray test score is shown separately because it is not operator-matched to the observations.

Neural manifest SHA-256: `df4c313bd13c7e555ff684e5d29e5d4744f485de1fdd4b96b3a9410de0e51fcc`  
Classical manifest SHA-256: `a83cb8f76ce81882b1026c837bbc271415cc0d8081e2e9ee9ff9bad0639f9254`

## gaussian_anomaly

| Metric | MIMIR mean ± SD | Classical mean ± SD | Ratio of means (MIMIR / classical) | Paired bootstrap 95% interval |
|---|---:|---:|---:|---:|
| independent_fmm_test_tt_rmse_s | 0.152068 ± 0.0137 | 0.151555 ± 0.00586 | 1.0034 | [0.9485, 1.0569] |
| post_selection_velocity_rmse_km_s | 0.157604 ± 0.0455 | 0.136413 ± 0.022 | 1.1553 | [0.9619, 1.4031] |

Seed-level predictions, selections, runtime and memory are in `paired-analysis.json`.

## layered

| Metric | MIMIR mean ± SD | Classical mean ± SD | Ratio of means (MIMIR / classical) | Paired bootstrap 95% interval |
|---|---:|---:|---:|---:|
| independent_fmm_test_tt_rmse_s | 0.165346 ± 0.0164 | 0.173089 ± 0.0228 | 0.9553 | [0.8754, 1.0505] |
| post_selection_velocity_rmse_km_s | 0.298066 ± 0.0735 | 0.535287 ± 0.0632 | 0.5568 | [0.4918, 0.6566] |

Seed-level predictions, selections, runtime and memory are in `paired-analysis.json`.

## curvefault_lookalike

| Metric | MIMIR mean ± SD | Classical mean ± SD | Ratio of means (MIMIR / classical) | Paired bootstrap 95% interval |
|---|---:|---:|---:|---:|
| independent_fmm_test_tt_rmse_s | 0.154312 ± 0.0259 | 0.153754 ± 0.0145 | 1.0036 | [0.8707, 1.1405] |
| post_selection_velocity_rmse_km_s | 0.332311 ± 0.0427 | 0.543898 ± 0.0558 | 0.6110 | [0.5397, 0.6901] |

Seed-level predictions, selections, runtime and memory are in `paired-analysis.json`.

Truth-derived model errors are post-selection synthetic diagnostics. The neural straight-ray loss is not treated as the primary common-operator comparison. No advantage is claimed unless the declared product gates and independent review support it.
