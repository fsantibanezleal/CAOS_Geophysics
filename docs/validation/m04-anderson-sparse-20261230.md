# M04 bounded sparse mixing on development folds

The [stable-difference diagnostic](m04-stable-sparse-20261230.md) resolved
inner cancellation but fixed relaxation still reached the 20-update IRLS cap
on two beta-100 development folds. The [new bridge](../../data-pipeline/magnetic_anderson_sparse.py)
adds depth-four Anderson mixing of the IRLS fixed-point map. It uses an SVD
least-squares solve with relative rank cutoff 1e-12, rejects rank-deficient
or coefficient-L1-above-10 proposals, clips to the original box, and accepts
only a lower true fixed-epsilon objective than the best plain or bounded
relaxation proposal. Mixing memory resets at each epsilon. The original
eight epsilons, 20 updates per stage, gradient and relative-change limits,
monotonicity check, inner KKT, 250-step cap, time and memory limits remain.

## Development-only result

The S2-A request SHA-256 is
`1cd4856c59b9b3b680ee83be1e024dd4a06cd9c43799028fc3ba055bf6aa7e7a`.
Beta 100 was tested sequentially on the three development fit partitions with
one numerical thread. All stages converged and all recorded monotonicity
checks passed. No validation or outer scores were computed. The terminal
values and file hashes below refer to the external receipts in
`E:/_Datos/CAOS_Geophysics/research-runs`.

| Fold | Updates | True gradient / limit | Relative change | Receipt file SHA-256 |
| --- | --- | --- | --- | --- |
| 0 | 49 | 2.36519e-4 / 2.41948e-4 | 7.52795e-6 | `25db2e8e993e9152ae4c0b662c0d1f8e79b4a605fa839c47e6f120245e73bcac` |
| 1 | 56 | 1.18775e-4 / 1.48690e-4 | 2.28912e-6 | `743dad816a020b0e78dd54f9b2b9b4999801a48e7129a8861e9c437a718a8a21` |
| 2 | 52 | 1.56561e-5 / 1.68466e-4 | 6.15359e-6 | `1e1717e4d91a906b9d470ac84a9c9bad903687118b4834564446e00f8d42eced` |

The receipts are named `m04-anderson-sparse-b100-f{0,1,2}-20261230.json`.
They bind the source inventory, request, geometry, fit rows and allocation.
The maximum inner normalized KKT was below 1e-8 in each fold. This is
numerical development evidence for a changed solver. The original frozen
matrix and selected L2 model remain unchanged. A prospective full development
grid and selection under the new solver policy would be needed before a new
selection. No predictive, field or production acceptance follows from these
fits, and the consumed outer holdout was not reopened.

Use [the single-fold CLI](../../scripts/run_m04_anderson_sparse.py) with
`--help` for reproduction. It requires a request hash and a new output file
under the external data root.
