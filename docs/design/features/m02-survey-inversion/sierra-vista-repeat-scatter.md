# Sierra Vista repeat-derived scatter

The [USGS CC0 release](https://doi.org/10.5066/F7SQ8XHX) contains adjusted
2014 and 2015 gravity, marginal standard deviations and change estimates.
The [survey report](https://doi.org/10.3133/ofr20161155) describes relative and
absolute gravity combined by least-squares network adjustment. The release
does not establish independent station errors or provide a reviewed CBA
covariance. The two epochs were acquired to study aquifer change, so their
difference includes physical signal. The 2014 value is a temporal reference
for change, not an independently measured spatial background for M02.

## Conditional diagnostic

For station (i), let (d_i=g_{i,2015}-g_{i,2014}). For disjoint nearby
stations (i,j), form (c_{ij}=d_i-d_j). If true change is equal within
each pair and all four errors are independent, Gaussian and have common
standard deviation (σ), then the contrast has standard deviation
(2σ). The diagnostic reports

\[
\hat\sigma_{\mathrm{conditional}}
=\frac{\operatorname{median}_{(i,j)}|c_{ij}|}{2\,\Phi^{-1}(0.75)}.
\]

The zero-centred scale assumes zero expected contrast. A second diagnostic
divides each contrast by the square root of the sum of the four published
marginal variances, then takes the median absolute standardized contrast
divided by (Φ^{-1}(0.75)). This compares the observed contrast scale with
the published marginals under an independence assumption. Neither statistic
is a calibrated station uncertainty. Spatially varying hydrologic change
can inflate contrasts. Shared bases, network adjustment and common-mode
errors can suppress or alter them. Unequal epoch variances invalidate the
common-variance interpretation. These effects cannot be identified from
two adjusted epochs alone.

## Source and partition

The tool verifies the original DBF, SHP and PRJ against the existing
`sierra_vista_gravity_qc` pins. It uses NAD83(2011) / UTM zone 12N for
distances, excludes known handheld or prior positions and geometry
disagreements, and partitions 5 km blocks by a fixed hash. Development
stations within 1 km of outer stations are excluded. Disjoint nearest pairs
within 10 km are chosen using geometry alone. These distances are design
choices, not proof of locally constant change. The report replays the plan
before decoding development gravity and marginal SD fields.

The pinned 58 records yield 41 development rows, 7 outer rows, 10 position
exclusions and 19 pairs. The conditional scatter is 2.3722 µGal and the
conditional marginal scale factor is 0.5781. Earlier aggregate QC already
examined the public source. The outer rows are excluded from this estimate,
but are not an independently acquired or historically sealed holdout.
The report retains source identities, development values and pair contrasts.

## Run locally

Use the external source directory described in
[the candidate review](../../../research/sierra-vista-m02-qualification.md).
Create new output paths for each run.

```powershell
$d = 'E:/_Datos/CAOS_Geophysics/data/downloads/sierra-vista-usgs-2015'
python -B data-pipeline/sierra_vista_m02_repeat_scatter.py plan --source-dir $d --output E:/_Temp/sv-plan.json
python -B data-pipeline/sierra_vista_m02_repeat_scatter.py report --source-dir $d --plan E:/_Temp/sv-plan.json --output E:/_Temp/sv-scatter.json
```

Set `GEOPHYSICS_SIERRA_VISTA_SOURCE_DIR` to include the authentic-source
test in `tests/data/test_sierra_vista_m02_repeat_scatter.py`.

## Admission boundary

The result always remains modelling-ineligible. An independent anomaly
background cannot be recovered from this time series by assuming the
first epoch is a background. Admission still requires a reviewed gravity
reduction and its propagated uncertainties, network covariance or a
defensible reviewed approximation, independently constrained background,
continuous surface and receiver geometry, and independent validation.
Same-epoch repeat occupations with base and calibration lineage would help
separate repeatability from temporal change. No inferred scale is exported
as an inversion weight.
