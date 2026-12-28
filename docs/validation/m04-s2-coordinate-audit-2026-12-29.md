# Historical M04 S2 coordinate audit

## Scope and source

The audit calls only `_truth_components` on newly specified single prisms.
It uses four inducing directions, three nearby receivers and three distant
receivers, plus a separate remanence control. No S2 acquisition, truth file,
model, selection or sealed outer receipt is opened. The pinned source remains
unchanged. The audit does not quantify effects on any sealed S2 score.

The [historical generator](../../tests/fixtures/magnetic_survey/generate.py)
matches Git commit `97e4958ef2791510e401230bb19ffec083c33369`, with Git blob
content SHA-256 `7d1cbd7e01788e9b319476fad5977778d50abe58fc7ffc8b6c9870d5a472c491`.
The audit checks the local source against that commit before importing it.

| Source lines | Observation |
| --- | --- |
| 72–75 | `_body_bounds` negates and reverses the vertical bounds. |
| 78–82 | `_field_vector` returns the east, north, up direction with negative sine of positive-down inclination. |
| 87–99 | The helper negates receiver height, passes the induced vector unchanged, flips remanent vertical magnetization, and returns Choclo components without flipping the vertical output. |
| 107–112 | Linear TMI projects those returned components onto the ENU field direction. |

[Choclo 0.3.2 magnetic field API](https://www.fatiando.org/choclo/latest/api/generated/choclo.prism.magnetic_field.html)
uses upward coordinates, bottom and top bounds, upward magnetization and an
upward output component. The historical helper therefore mixes conventions.
Let R be diag(1,1,-1) and G the physical ENU prism map from magnetization to
field. For induced magnetization M and remanence Mr, the historical helper
returns R G R M + R G Mr instead of G M + G Mr. This follows from reflecting
both the prism and receiver geometry through the vertical axis while leaving
Choclo's output in its reflected frame. The induced input also needs the
reflection to represent the same physical vector in that frame.

## Signed controls

The independent far-field reference uses the dipole moment M times prism
volume and the ENU dipole tensor. Correct Choclo and production SimPEG
components agree on all six receivers at absolute tolerance 1e-7 nT and
relative tolerance 2e-8. The dipole approximation is evaluated only at distant
receivers. Relative errors use the norm of the complete compared vector array.

| Inclination, declination | SimPEG vs ENU Choclo max abs (nT) | ENU Choclo vs dipole | Historical vs ENU Choclo |
| --- | ---: | ---: | ---: |
| 0°, 90° | 1.09e-12 | 1.21e-5 | 1.577 |
| 0°, 0° | 1.09e-12 | 1.16e-5 | 1.160 |
| 90°, 0° | 3.24e-13 | 1.22e-5 | 1.315 |
| 37°, -73° | 7.61e-13 | 1.19e-5 | 1.557 |

For the first near receiver in the oblique case, correct ENU components are
(-3.240597, 2.542417, -7.121791) nT. The historical helper returns
(3.269333, -1.020661, 2.522135) nT. Across induced cases the reflected formula
matches the historical helper within 5.33e-13 nT. The remanence-only control
matches R G Mr within 8.89e-13 nT and differs from the correct ENU field by
1.597 in relative norm.

## Interpretation and limits

The mismatch affects the physical interpretation of generated components.
For a purely horizontal or vertical induced field, the linear projection can
remain unchanged despite component errors. Oblique fields and general
remanence can change the projected anomaly. Zero magnetization remains zero.
The numerical impact on each sealed S2 observable and on model selection or
outer scores is unmeasured. No historical result is replaced or reclassified by
this bounded audit. Any corrected acquisition needs a distinct version and
fresh evaluation evidence.

The audit ran with Choclo 0.3.2, SimPEG 0.25.2, Geoana 0.8.1 and NumPy 2.2.6.
Three focused tests passed. The full signed control receipt is retained at
`E:/_Temp/geophysics-m04-s2-coordinate-audit-20261229.json` with SHA-256
`010613a1ce768cc6a734ff0f2f8cb5f069983bd6e070cfed4774bc2a4536c02f`.
The script `scripts/audit_m04_s2_coordinates.py` accepts a new output file
under `E:/_Temp` and refuses to overwrite an existing receipt.
