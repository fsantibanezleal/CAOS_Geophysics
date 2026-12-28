# San Bernardino gravity field intake

The [USGS Open-File Report 00-193](https://pubs.usgs.gov/of/2000/0193/)
publishes principal gravity facts near San Bernardino, California
([DOI](https://doi.org/10.3133/ofr00193)). The
[machine-readable metadata](https://geo-nsdi.er.usgs.gov/metadata/open-file/00-193/metadata.html)
reports no access or use constraints. The
[USGS licensing policy](https://www.usgs.gov/data-management/data-licensing)
explains the US public-domain status of US government works and the need to
check third-party material. This adapter uses the USGS gravity table and its
USGS metadata and readme only. Attribute Anderson, Roberts and Jachens and
retain the source citation. The report also discusses other agencies' data.

## Evidence and limits

The [readme](https://pubs.usgs.gov/of/2000/0193/readme.txt) identifies NAD27
horizontal coordinates, a 1929 vertical datum, IGSN71 observed gravity,
GRS67, and a 2.67 g/cm³ reduction density. Coordinates are degrees and
hundredths of minutes, and elevation is in feet. The fixed-width table
contains free-air, simple Bouguer, inner and total terrain, complete Bouguer
and isostatic values. The compact observed-gravity token is retained without
inventing a leading digit or treating it as an absolute measurement.

The metadata describe elevation uncertainty of 5–10 cm, typical drift
uncertainty below 0.05 mGal, and terrain correction accuracy estimated within
10% of the correction. They describe reduced anomalies as accurate to 1–2 mGal
overall, with better accuracy on flats and 0.4–1.5 mGal terrain uncertainty
in mountains. These are published accuracy descriptions, not per-station
CBA standard deviations or a covariance matrix. The adapter exposes
0.1 × |terrain correction| as an accuracy scale only. It never uses that
scale as an inversion weight. CBA − SBA − terrain is a diagnostic containing
the curvature contribution and rounding, not a correction to apply again.
No independent background, continuous surface, receiver-to-surface model,
or independent acquisition holdout is established by this release.

## Reproducible acquisition and review

Install the pipeline dependencies, including pyproj, in the documented
environment. Use an external dataset directory and new output files. The
commands below use PowerShell and an already configured Python environment.

```powershell
$d = 'E:/_Datos/CAOS_Geophysics/data/downloads/san-bernardino-ofr00193'
python -B data-pipeline/san_bernardino_m02_intake.py acquire --directory $d
python -B data-pipeline/san_bernardino_m02_intake.py plan --directory $d --output E:/_Temp/sb-plan-v1.json
python -B data-pipeline/san_bernardino_m02_intake.py report --directory $d --plan E:/_Temp/sb-plan-v1.json --output E:/_Temp/sb-report-v1.json
```

Acquisition requires a new directory and verifies all three downloads before
writing. For an existing acquisition, start at `plan`. The code pins URLs,
lengths and locally observed SHA-256 digests. These are reproducibility pins,
not USGS-signed checksums. Changed upstream bytes fail closed and require
review. No source or output is overwritten.

The plan uses NAD27 / UTM zone 11N coordinates and station identifiers only.
It selects 20% of 1 km blocks by a deterministic hash, excludes development
stations within 100 m of outer stations, excludes every occurrence of a
duplicate station ID, and excludes blocks containing previously inspected
rows. Source row indices are zero-based. The report replays the plan before
decoding development observations. Row hashes cover the 80 ASCII characters
without line endings. The source remains publicly accessible, so this is
procedural separation, not a blind or independent survey.

For the pinned release, 615 records yield 495 development rows, 112 outer
rows, 6 excluded in inspected blocks and 2 excluded for a duplicate ID.
The report explicitly remains modelling-ineligible. Before admission, obtain
traceable propagated uncertainty or reviewed covariance, a fixed background,
continuous surface and receiver geometry, and independent validation evidence.
The source's isostatic residual does not automatically supply that background.

Run the focused tests with `GEOPHYSICS_SAN_BERNARDINO_SOURCE_DIR` set to
the external directory to include the real-source check. Without it, only
authored controls run. No inversion or field-recovery claim is made.
