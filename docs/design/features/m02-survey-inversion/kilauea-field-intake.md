# Kīlauea development-only field intake

The [USGS Kīlauea release](https://doi.org/10.5066/P1QQTADD) is CC0.
The intake binds the original 57,870-byte CSV, the 22,154-byte FGDC metadata
and the existing geometry-only split receipt. The source hashes and download
links are recorded in the [source review](../../../research/kilauea-m02-candidate.md).
It rejects changed source bytes, metadata or split receipts before emitting
development evidence. The original files and any detailed output stay outside
the repository.

The report retains source row indices, original tokens and row hashes alongside
published CBA, the independently reconstructed correction expression and its
signed discrepancy. The coordinate check projects longitude/latitude from
WGS84 to UTM 5N with explicit axis order and compares the supplied easting and
northing. Height references and their reported errors remain separate.
The ellipsoid-minus-orthometric difference is diagnostic and is not a new
geoid model. The report records the projection library versions and source
implementation hashes.

On the pinned source, the 250 development rows have 47 formula discrepancies
above the 0.00001 mGal arithmetic diagnostic threshold. The maximum absolute
discrepancy is 0.011976499 mGal. The maximum horizontal discrepancy is
0.000500106 m. These numbers do not establish CBA accuracy. The 53 outer rows,
three pre-exposed/base rows and any embargo rows are excluded from numerical
QC. The CSV parser reads their text to construct the geometry split, but their
gravity and height values are not converted or scored.

No CBA uncertainty is supplied by the reading standard deviation. The report
leaves `cba_sigma_mgal` null and remains modelling-ineligible. A reviewed
propagated CBA uncertainty or covariance, correction reconciliation, fixed
background/reference, continuous surface and receiver-to-surface geometry, and
independent holdout and alternative-model evidence are still required.
No solver request or field inversion is produced.

Run with the pinned external files and an optional new absolute output path.

```text
python data-pipeline/kilauea_m02_field_intake.py --source <csv> --metadata <xml> --plan <plan> --output <new-external-json>
python -m pytest tests/data/test_kilauea_m02_field_intake.py
```

Set `GEOPHYSICS_KILAUEA_SOURCE_DIR` to the external source directory to run
the authentic-source test. The remaining tests use explicitly authored controls.
