# Sierra Vista covariance and background sensitivity

This diagnostic uses the [USGS CC0 Sierra Vista release](https://doi.org/10.5066/F7SQ8XHX)
and the [source-bound repeat plan](sierra-vista-repeat-scatter.md). The
[survey report](https://doi.org/10.3133/ofr20161155) describes network adjustment.
Published marginal SDs do not specify the joint covariance. The diagnostic
therefore varies explicit assumptions and keeps modelling eligibility false.
It does not derive an independently observed spatial background.

## Covariance scenarios

For development stations only, define the temporal change
`d = g2015 - g2014` in µGal. Let `D14` and `D15` be diagonal matrices of
the published marginal SDs. The assumed spatial correlation is
`Rij = (1-rho) Iij + rho exp(-distanceij / L)`. The two epochs have
covariances `D14 R D14` and `D15 R D15`, with cross-covariance
`gamma D14 R D15`. The covariance of the difference is the sum of the
within-epoch covariances minus the cross-covariance and its transpose.
Distances are in NAD83(2011) / UTM zone 12N metres. Positive definiteness
is checked before fitting.

The four scenarios use independence, 5 km spatial correlation with
`rho=0.5`, the same spatial model with `gamma=0.5`, and a 20 km spatial
model with `rho=0.8`. Unspecified epoch correlation is zero. These values
are sensitivity hypotheses, not estimates from USGS observations.

## Background and residuals

Each scenario fits a constant and a plane by generalized least squares to
the development changes. Plane coordinates are centred at the development
centroid and scaled to kilometres. The coefficients have units of µGal
and µGal/km. With design matrix `X` and assumed covariance `C`, the
fitted background is `H d`, where
`H = X (Xᵀ C⁻¹ X)⁻¹ Xᵀ C⁻¹`. The conditional residual covariance is
`(I-H) C (I-H)ᵀ`. The report includes coefficients, coefficient covariance,
per-row fitted changes, residuals and conditional residual SDs. It also
reports shifts from the independent constant scenario.

This is an in-sample temporal trend sensitivity analysis. Residual RMS
cannot establish predictive skill, and a plane can absorb real geological
or hydrological signal. Propagated SDs exclude model discrepancy and do not
establish CBA uncertainty. A fixed independently measured background,
gravity reductions and receiver geometry remain necessary for M02 admission.

## Reproduce

Create the geometry-only plan as described in the repeat-scatter guide, then
run the following command with a new external output path.

~~~powershell
$d = 'E:/_Datos/CAOS_Geophysics/data/downloads/sierra-vista-usgs-2015'
python -B data-pipeline/sierra_vista_m02_sensitivity.py --source-dir $d --plan E:/_Temp/sv-plan.json --output E:/_Temp/sv-sensitivity.json
~~~

The source hashes and plan are checked before decoding development gravity.
The seven outer stations are excluded from all fits and sensitivity
calculations. Earlier aggregate QC examined the public release, so this
partition is not a historically sealed independent validation set. The
report records source and implementation hashes, library versions and the
development inputs. Dense calculations are limited to 128 rows.

For the pinned release, 41 development stations produce eight scenarios.
Independent constant and plane fits have in-sample RMS of 7.884 and
5.644 µGal respectively. The plane shifts the fitted background by up to
11.363 µGal relative to the independent constant. The shared-epoch
scenario changes the plane's conditional residual SD by up to 3.485 µGal
relative to that same baseline. These differences illustrate sensitivity
only. They do not validate any scenario.

Run `tests/data/test_sierra_vista_m02_sensitivity.py` with
`GEOPHYSICS_SIERRA_VISTA_SOURCE_DIR` set to the external source directory
to include the authentic-source and outer-isolation checks.
