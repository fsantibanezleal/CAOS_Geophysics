# M04 next gate: independent field prediction

The [M04 requirements](../design/features/m04-survey-inversion/requirements.md)
leave MI-419 open. The [selection and refit](m04-mixed-grid-20261230.md)
establish numerical convergence on authored S2-A data. They do not establish
independent field prediction. MI-411 requires a frozen model and one-time
evaluation of a genuinely unconsumed partition. The historical S2-A outer
result remains negative and consumed. The [coordinate audit](m04-s2-coordinate-audit-2026-12-29.md)
also limits interpretation of the historical synthetic generator. No S2 outer
values were opened or rescored for this review.

## Fresh source screen

The [USGS Wisconsin 1997–98 release](https://doi.org/10.3133/ofr9928)
contains real flight-line measurements. The [format report](https://pubs.usgs.gov/of/1999/of99-028/pdf/wisc1997.pdf)
was retrieved and inspected. Its field descriptions on pages 4–5 distinguish
raw, diurnally corrected and IGRF-removed intensities and identify GPS elevation
and horizontal datum. These records do not establish the complete M04
physical/noise and independent-holdout contract. In particular, an IGRF-removed
channel does not establish a source-bound uniform inducing field, and numeric
field precision is not a measured covariance. Vertical datum/transform,
induced-only applicability, per-observation uncertainty and cross-partition
dependence require independent supporting records. Flight IDs alone do not
prove independence after shared processing. No field inversion was run.

| Retrieved metadata | SHA-256 |
| --- | --- |
| [USGS report PDF](https://pubs.usgs.gov/of/1999/of99-028/pdf/wisc1997.pdf), 2,348,780 bytes | `4639ba58ee8d70118f73eca774a3d1ac04f5160c6c03c8f938e8869cba51b4e4` |
| [USGS data index](https://pubs.usgs.gov/of/1999/of99-028/), 11,661 bytes | `bf58fea975217f27231972ad2921333493cd012d137b7bc771795c05f525ff03` |

These hashes identify the retrieved metadata, not a complete survey archive.
No rights to redistribute contractor data were inferred. The prior
[field screen](m04-field-source-screen-20261230.md) and
[Poncha custody review](m04-poncha-independent-custody.md) retain their
limitations. Frenchman Flat has remanence and lacks independently established
observation uncertainty. Its reserved profiles remain unscored.

## Closure condition

The named MI-419 test `test_full_source_eligibility_and_holdout` and its two
companion tests passed. They verify inventory/holdout refusal and custody, not
field accuracy. No screened source currently supplies the complete documented
field, correction, uncertainty and independent acquisition evidence required
for a defensible field score. The [local field intake](../guides/m04-field-intake.md)
can seal original geometry and validate supplied supporting records. Obtain an
eligible acquisition with documented rights, metric datum and sensor positions,
uniform inducing field and epoch, correction lineage, measured or propagated
uncertainty, and a prospectively reserved independent acquisition or justified
independent partition. Then calibrate on development rows, freeze the selected
model and evaluate the reserved rows once under the unchanged protocol.

MI-419 and full M04 scientific acceptance remain open. Native containment,
durability, UI and online admission remain separately governed by MI-420 and
the [design](../design/features/m04-survey-inversion/design.md). No synthetic
result or metadata-only screen closes the field gate.
