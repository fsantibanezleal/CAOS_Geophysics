# Truxton gravity field QC

The public Workbench instrument at `/app?instrument=truxton-gravity-qc` displays 149 published adjusted stations. It supports station selection on an equal-scale local ENU map and on anomaly/elevation and station-gravity SD plots. The instrument is for QC only. It does not admit the survey for inversion.

## Source and rights

The [USGS release record](https://www.usgs.gov/data/gravity-data-truxton-area-northwestern-arizona) lists Jeffrey R. Kennedy and Libby M. Wildermuth and marks the work CC0 1.0. The pinned tabular FGDC XML instead lists Jeffrey R. Kennedy and Libby M. Kahler. Both citations are retained in the view without assuming why they differ. [DOI 10.5066/P9ONSNAH](https://doi.org/10.5066/P9ONSNAH).

The source-bound builder reuses the existing screen and checks the exact original CSV and XML bytes. The browser checks the baked asset before rendering.

| Member | SHA-256 |
| --- | --- |
| CSV | `fc0e69d40ace42806259d28a2af2a643f92d5d337e598c2d286ba63bb16eadaa` |
| XML | `4c891947a8134ea1fa18da7edb6ae05fbeffafc03f3d2a6620ba6b12c045ab45` |
| Browser JSON | `1483dcf20c5a972913d4d5c225e43b0ddea853ee7cd94588dc16e0775b0036b9` |

## Interpretation

Station gravity SD ranges from 0.010 to 0.043 mGal. It is not propagated CBA uncertainty. Network covariance and correction uncertainty are unavailable. The published rounded correction terms close to within 0.006 mGal. Local ENU uses GRS80 geodetic-to-ECEF coordinates and a mean geographic origin with ellipsoidal height. NAVD88 GEOID12B elevation remains separate.

An independent EPSG:6318 to EPSG:6341 projection of the rounded geographic coordinates differs from the published UTM values by 1.2843 m on average and 1.8333 m at maximum. Coordinate rounding and representation limit this comparison. It does not establish survey accuracy or independently validate the observations.

## Reproduction

Run `python scripts/bake_truxton_gravity_qc.py --source E:/_Datos/CAOS_Geophysics/data/truxton-20261228 --output E:/_Temp/truxton-qc-rebuild.json` with the pipeline environment. The output must not already exist. Set `GEOPHYSICS_TRUXTON_SOURCE` to the source directory when running `tests/data/test_truxton_gravity_qc.py` to include the exact rebuild test. The focused frontend tests are `src/test/truxton-gravity-qc.test.ts` and `e2e/truxton-gravity-qc.spec.ts`.
