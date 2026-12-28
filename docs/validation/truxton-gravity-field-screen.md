# Truxton gravity field screening

The [USGS Truxton release](https://doi.org/10.5066/P9ONSNAH) is CC0 and contains
network-adjusted gravity, coordinates, standard deviations and complete Bouguer
anomalies. The [catalogue record](https://www.sciencebase.gov/catalog/item/5b156f66e4b092d9651e1e30)
describes the source survey and processing. The local screen verifies both the
CSV and FGDC metadata before parsing. No raw field bytes are committed.

The CSV has 149 unique stations and two empty trailing records. The station-gravity
standard deviations range from 0.010 to 0.043 mGal. The maximum discrepancy
between the documented CBA formula and rounded published CBA is 0.006 mGal.
Coordinates are NAD83(2011) epoch 2010, UTM zone 12N. Heights include both
GRS80 ellipsoidal and NAVD88 GEOID12B values.

The metadata defines SD as the station-gravity standard deviation from the
network adjustment. It does not establish the propagated CBA uncertainty or
network covariance. The vertical transformation uncertainty and spatially
correlated terrain/correction errors also remain unquantified. Consequently
this is an authentic QC candidate, with modelling ineligible. No field inverse,
geological truth or M02 acceptance is claimed.

Acquire the exact provider files in an existing external directory, then run
the screen. Both commands refuse mismatched bytes. Existing originals are
verified without being overwritten.

```powershell
python -B scripts/acquire_truxton_gravity.py --directory E:/_Datos/truxton
python -B scripts/screen_truxton_gravity.py E:/_Datos/truxton/Truxton_AdjustedGravity_tabular.csv E:/_Datos/truxton/Truxton_AdjustedGravity_tabular.xml
```

| Source member | SHA-256 |
| --- | --- |
| CSV, 20,903 bytes | `fc0e69d40ace42806259d28a2af2a643f92d5d337e598c2d286ba63bb16eadaa` |
| FGDC XML, 19,150 bytes | `4c891947a8134ea1fa18da7edb6ae05fbeffafc03f3d2a6620ba6b12c045ab45` |

Set `GEOPHYSICS_TRUXTON_SOURCE` to the directory containing the two files
to run the source-bound test. Any later eligibility decision requires independent
correction and uncertainty evidence plus a locked spatial holdout and
alternative-model checks. A station SD alone is insufficient.

## Correlation sensitivity

The separate `truxton_uncertainty.sensitivity` calculation illustrates
hypothetical equicorrelated errors in the unweighted mean of station gravity.
For marginal deviations `s_i`, variance is
`[(1-rho) sum(s_i²) + rho (sum(s_i))²] / n²`. The published marginals give
0.002362 mGal at rho=0, 0.009047 mGal at rho=0.1, and 0.027718 mGal at
rho=1. These are scenarios, not measured covariance or propagated CBA errors.
The calculation cannot qualify an inversion.
