# M04 acquisition comparison results

The [predeclared comparison](../design/features/m04-survey-inversion/development-acquisition-diagnostic.md)
ran once on a new synthetic control. Both designs used 160 training and
80 identical validation observations, the 384-cell vertical mesh, beta 1
and noise SD 0.3 nT. The paired training noise and common validation noise
were generated with seed 963421. No historical acquisition or outer score
was used.

| Metric | Baseline | Bracketed lines |
| --- | ---: | ---: |
| Training RMS, nT | 0.27340 | 0.26218 |
| Validation RMS, nT | 0.49027 | 0.34997 |
| Clean validation RMS, nT | 0.38786 | 0.19332 |
| Validation standardized quadratic | 213.660 | 108.867 |
| Normalized projected KKT | 2.13e-15 | 2.94e-15 |

Bracketing reduced noisy validation RMS by 28.6% and clean validation RMS
by 50.2%. Its noisy RMS remains 1.17 times the declared noise SD. Line 11
had the largest bracketed validation RMS at 0.48140 nT. Both fits passed
the original 1e-12 KKT limit.

The [audit](../../scripts/experiment_m04_development_acquisition.py) replayed
both saved models through the production forward operator, checked the
original gradient and independently calculated face penalty, and reproduced
the validation scores. Maximum Choclo and production forward difference
was 1.66e-11 nT. All ten audit checks passed.

## Feasibility and limits

The alternative is promising when survey lines can be placed before
acquisition and the region requiring prediction is known. It gives each
validation line a training line 72.5 m on each side. It also removes coverage
near the original first line. A survey owner would need to assess that loss,
flight constraints and the intended prediction area. This experiment does
not establish improvement for arbitrary locations or measured surveys.
Existing observations cannot be moved to these positions. No production
policy or acceptance threshold changed. M04 field and full method acceptance
remain open.

## Evidence

The external design SHA-256 is
`b7f8cf1c04a406331e581f533dc7858548cc642930d0418ee785a105961c91f1`.
The report SHA-256 is
`6bcee768f4e66664dda8475e7896aea946029e2bcf6ecf4c3e2325aa8224a85d`.
The audit receipt SHA-256 is
`6bef82d2a288d5b54559ef0c5a5613e6dbffb1c42a9aa2e2af7adceb7b8e2bcc`.
The design binds code hashes and versions. The report binds model and
observation hashes. A new run can have different timing fields.

```powershell
python -B scripts/experiment_m04_development_acquisition.py --output E:/_Temp/m04-acquisition-new
python -B scripts/experiment_m04_development_acquisition.py --audit E:/_Temp/m04-development-acquisition-20261229 --output E:/_Temp/m04-acquisition-audit-new.json
```
