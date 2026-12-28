# USGS Southwest absolute gravity repeats

The [USGS CC0 release](https://doi.org/10.5066/P984HN6J) identifies the
[published measurement layer](https://services.arcgis.com/v01gqwM5QqNysAAi/arcgis/rest/services/sgp_agdb_measurements/FeatureServer/0).
The 2026-12-27 acquisition used an object-ID inventory and five complete
pages. The source is mutable. The original response bytes and manifest are
retained in external dataset storage. The compact browser derivative includes
their hashes and the analysis hash
`f108e954aaacd5c30a446a6dd833a2ae599fb62cc38f616d5c7cf26331c4aba4`.
Its SHA-256 is `7fedf6e6f3074134d2785dadc87ab8c26939acdcb2be3b569931f0da297a75d2`.

The analysis retains 2,226 measurements, 344 distinct station/position/height
groups and 256 repeated groups. A group requires exact station name, NAD83
position, NAVD88 elevation and transfer height. The difference is relative to
the first chronological observation in the same group. The published gravity
and uncertainty are converted from microGal to mGal by division by 1,000.
Reported measurement uncertainty is shown separately from observed temporal
variation. No covariance or independent error for a difference is inferred.

The explorer also fits an intercept and linear time slope using inverse
reported variance weights. It displays fitted changes, residuals, chi-square,
residual degrees of freedom and the conditional slope standard deviation.
Time is measured in Julian years of 365.25 days. The conditional uncertainty
assumes independent, correctly specified measurement errors. It does not
estimate correlated instrument errors or establish a hydrological trend.
Two observations yield zero residual degrees of freedom. Coincident times
cannot determine a slope.

The transfer height is above the station. It is not an ellipsoidal height.
The NAVD88 elevation and NAD83 position remain in the source frame. Repeat
changes may include hydrology and correlated instrument or network effects.
This source does not by itself qualify as an independently validated 3D
inversion or a WGS84 ellipsoidal correction input.

Reproduce in a new external directory with
`python data-pipeline/usgs_absolute_gravity.py --output E:\_Datos\usgs-sgp-new`.
Use `--resume` only for an interrupted acquisition in the same directory.
To regenerate the compact derivative, use `--export-view-from` with that
directory and `--output` with a new filename. An evolving source may produce
different hashes, which require review before replacing the pinned view.
Export replays the original responses and verifies the complete analysis before
writing the derivative.
