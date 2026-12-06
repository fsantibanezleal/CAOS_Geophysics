# CPU2 terminal-certificate current-source replay

## Result

The locked synthetic family-0 / condition-0, beta-candidate-6, fold-2 replay
passed on 2026-12-05. Pytest reports one pass, zero failures, zero skips, and
45.878 seconds wall time (13.338 seconds test-call time). The fit itself took
11.046 seconds and retained the 20 prescribed weight updates and 77 total
iterations. The final native inner solve used zero iterations and left the
model unchanged.

The first of the final three relative weight changes remains
`1.0348163696477964e-6`, above the existing `1e-6` change rule. The final two
changes are exact no-ops. The certificate therefore uses the separately
approved terminal proof: exact equality of saved, final-inner and canonical
models; exact equality of canonical and adopted sparse weights; projected KKT
infinity norm `3.765876499528531e-13`; and a positive strict-convexity lower
bound `1.44e10` for the fixed weighted quadratic. The test independently
rebuilds SimPEG `Sparse`, thresholds, weights, gradient and box-projected KKT
value before comparing certificate hashes and values.

This is one synthetic fold. The JUnit property records
`research_only=true` and `product_acceptance=false`. It does not establish
candidate selection, outer predictive quality, field eligibility, complete
M02 acceptance or product/release readiness.

## Reproduction and evidence identity

From the repository root, using `.venv-pipeline` and one native math thread:

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:NUMEXPR_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& .\.venv-pipeline\Scripts\python.exe -u -m pytest `
  tests/numerics/test_gravity_irls_corrected_matrix.py::test_cpu2_terminal_certificate_frozen_candidate6_fold2 `
  -vv -s -o addopts='' `
  --junitxml=E:\_Datos\CAOS_Geophysics\validation\cpu2-certificate-replay-20261205\junit.xml
```

The JUnit file is stored outside Git at the path above; SHA-256:
`30192d3cd984b82c09e26f03c013c096dd985699927f57386ff62b5ab1fc79ee`.

| Source | SHA-256 |
| --- | --- |
| `tests/numerics/test_gravity_irls_corrected_matrix.py` | `1e0bb18703c1a71a353c9bec6b3db6afd47105fad2cb507c442d1b5c7ebd8707` |
| `data-pipeline/gravity_irls_corrected.py` | `d5a6a80c75b22d3fd9b01f251d40443585b4c9cd24e5b27fa1d72a037bdc4b01` |
| `data-pipeline/gravity_irls_corrected_workflow.py` | `c9538fdf7aad5153c29cc319a65398489bd0c9b20b85b6598ce0bdf40927c6ba` |
| `data-pipeline/gravity_l2.py` | `fc6fd9216edd43c02b83fddedca007a782bc627073a9d08da069d29f75d4d016` |

The locked request SHA-256 is
`55f22d00f261b094736708bc0dae40581cdd4b7f34ee9ac699281964c72cb321` and the
CPU2 engine inventory SHA-256 is
`27220b385b6ab936459a99d48f731a8a5529384981dd12c2a730555f4fca4d93`.

The November report records a separate 24-scenario matrix (576 candidate-fold
fits and 24 selected final refits). Its three JUnit files and archive manifest
were absent from their recorded `E:\_worktrees\validation\geophysics\`
paths during this review. That matrix remains a reported historical result,
not a receipt reverified in this environment. No three-hour rerun was made.
