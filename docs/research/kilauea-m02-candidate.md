# Kīlauea 2023 measured gravity candidate

Reviewed 2026-12-28. [USGS release](https://doi.org/10.5066/P1QQTADD),
Ruggles and Flinders (2026), CC0. The
[USGS description](https://www.usgs.gov/data/complete-bouguer-gravity-data-kilauea-island-hawaii-2023)
documents the CG-6 survey, GNSS, drift, latitude, free-air and prism terrain
corrections. The terrain model uses 2.4 g/cm³ subaerial and 2.7 g/cm³ submarine
density. The [FGDC metadata](https://data.usgs.gov/datacatalog/metadata/USGS.693b93c1d4be0227fbb5a191.xml)
was retrieved as 22,154 bytes, SHA-256
f3368a3ce221c3b87d4198ff4045931bc32ab87599cfb0dc8a741edbbb0a903d.

## Source and local intake

The [USGS CSV](https://www.sciencebase.gov/catalog/file/get/693b93c1d4be0227fbb5a191?f=__disk__f9%2F86%2Fbd%2Ff986bd31a204e3ef0631576f83318f05252bec58)
was retrieved as 57,870 bytes, SHA-256
d3e86ee5866bc6d589778bf9b98882503f376b2ac473c94efc1240d35bba7df1.
This is a locally computed pin of the retrieved bytes. Keep the original in
external storage. The adapter rejects other bytes and preserves source columns.
WGS84 UTM zone 5N coordinates and both ellipsoidal and GEOID12B orthometric
heights are present. The metadata defines CBAGrav as
`MeterGrav + MDDriftCorr - DDriftCorr - LatCorr + FACorr - TerrCorr`.
StdDev describes the relative-gravity five-minute 10 Hz reading, and the
height error columns concern GNSS heights. Neither is a supplied CBA error.

## Prospective split and actual QC

The first data row was viewed during identification. Its entire 500 m block
is excluded from fitting and scoring, as are the two explicitly named base
records. The remaining station blocks use the M02 hash policy with seed
104729, 500 m blocks, origin (0,0) and 100 m buffer. These settings are a
preliminary design, not measured correlation lengths. There are 250
development, 53 outer and 3 excluded rows, with no outer embargo. Inner
fit/validation counts are 160/90, 175/75 and 165/85. Allocation agrees with
the existing M02 partition implementation on this geometry. The plan SHA-256
is 2b7d61071a4e801cf30ce12ef10205e2c11bcdb69428fa91d03a2ffb47ab248c.

Development-only checks found a maximum 0.011976499 mGal discrepancy against
the published formula, with 47 of 250 rows above the diagnostic tolerance
of 0.00001 mGal. This tolerance is a numerical diagnostic, not a source
accuracy requirement. No values were repaired. The source relative-reading
SD spans 0.000357772 to 2.560763944 mGal in development. Orthometric height
errors span 0.026 to 0.2 m. No outer observation values were used for QC or
model selection. The local original remains accessible, so this is a logical
split and does not provide access isolation or prove independent errors.

Run with the pinned CSV and a new external plan path:

```powershell
python data-pipeline/kilauea_gravity_candidate.py plan --source <csv> --plan <new-external-json>
python data-pipeline/kilauea_gravity_candidate.py qc --source <csv> --plan <external-json>
python -m pytest tests/data/test_kilauea_gravity_candidate.py
```

The first command refuses overwrite. QC recomputes and checks the plan before
reading development values. Tests cover held-out-value isolation, plan drift,
malformed geometry and source identity. No solver request is produced.

## SI-018 decision

This is a real processed anomaly survey, but full M02 admission remains
unestablished. Obtain or independently justify a traceable positive CBA
uncertainty or covariance including correction and shared-base effects.
The metadata does not provide a per-station propagated CBA SD. Resolve the
formula discrepancies with the provider or a reviewed lineage analysis.
Establish the gravity reference and fixed background, receiver-to-surface
relationship and suitable surface/mesh coverage. The terrain DEMs used in
the reduction do not by themselves supply the M02 mesh surface. Freeze these
choices independently of outer observations, then run matched held-out L2 and
alternative-model evaluations with the actual contract. Spatial separation
alone cannot establish statistical independence. Do not substitute StdDev,
a constant percentage or a guessed covariance for CBA uncertainty.
