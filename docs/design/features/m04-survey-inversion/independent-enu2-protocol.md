# M04 independent ENU2 predictive study

## Prospective protocol

This authored synthetic study uses a new 16-line acquisition at three nominal
heights, 512 receivers, and two induced prisms aligned to the declared
192-cell mesh. The physical field, bounds, prior lengths, Gaussian noise
(0.3 nT SD), and PCG64 seed are fixed in
[the source](../../data-pipeline/magnetic_independent_study.py).
The independent forward oracle uses Choclo ENU prism components and a
high-precision exact magnitude. No S2 request, model or truth is used to
generate or fit this study. It is synthetic evidence only.

The generator seals geometry, grouping, spatial blocks, buffer and partition
before generating measurements. It writes the design and source hashes first.
The fit uses the existing eight-beta, two-penalty development selection rule
and Newton solver, with unchanged limits. Sparse candidates require converged
same-fold L2 starts. The selected candidate is refitted on development rows and
frozen before the outer evaluator can open the reserved rows.

The predictive screen requires normalized outer RMS at most 3 and lower
weighted data misfit than the zero model. For correctly specified independent
Gaussian noise, normalized RMS near 1 is the reference scale. Three is a
conservative practical screen allowing model error, not a calibrated
confidence bound. The zero comparison checks that fitting adds predictive
value. Neither criterion establishes unique recovery or field validity.
An unsuccessful screen is retained without changing the protocol or retrying
on the consumed partition.

## Historical limitation

The retained S2-A outer receipt reports 20.64966 nT RMS versus 1.29865 nT on
development, with declared noise-normalized RMS 41.2993 and 2.5973.
Its aggregate metrics cannot identify the causal source of the error.
An [independent coordinate audit](m04-s2-coordinate-audit-2026-12-29.md)
found a reflected-frame mismatch in the historical generator using separate
signed controls. Its contribution to S2-A's outer score is unmeasured.
The old receipt and holdout remain consumed and unchanged.

## Execution

Use the pinned pipeline environment and one numerical thread. The study
directory must be a new absolute path under the external data root. Run
`scripts/run_m04_independent_study.py --directory NEW_DIRECTORY generate`,
then `calibrate`, `freeze`, and `evaluate` as separate stages.
The evaluator records a write-once intent in the shared exact-outer registry
before materializing outer observations. An interrupted evaluation is consumed.
Source and acquisition hashes are checked on every stage.
