# R-009 USGS field custody and repeat arithmetic

The frozen [USGS Southwest Gravity Program](https://doi.org/10.5066/P984HN6J)
measurement layer contains field observations. It supplies no true subsurface
density model. The audit therefore reports `field_truth` and `model_accuracy`
as null and `inversion_eligible` as false for this view. It does not turn a
repeat difference into a geological recovery score.

`data-pipeline/usgs_field_custody.py` binds the exact acquisition manifest and
browser view, replays the original response inventory and checks the saved
analysis and complete view. A separate calculation groups source measurements
by station, NAD83 position, NAVD88 elevation and transfer height. It checks
chronological identities, differences from the first visit, ranges and median
reported uncertainties. Source microGal values are converted using decimal
arithmetic. The `3e-10` mGal tolerance allows floating-point cancellation in
the exported absolute-gravity differences near 980,000 mGal.

The frozen acquisition passed for 2,226 measurements, 344 location/height
groups and 256 repeated groups. Maximum arithmetic discrepancy was
`2.038478830179713e-10` mGal. Two focused tests passed, including altered
differences, missing groups, reordered IDs and injected truth. The audit does
not infer cross-epoch covariance, ellipsoidal heights, hydrological corrections
or an independently validated density model.

Run with the frozen acquisition directory supplied as `SOURCE_DIR`.

```powershell
python -B data-pipeline/usgs_field_custody.py --source SOURCE_DIR --view data/derived/field/usgs-sgp/browser.json
```

The required manifest SHA-256 is
`875903a3b1a19a7516078551dadd3d4595e4c16d78c8ee1dd531f4a226a1955c`.
The view SHA-256 is
`7fedf6e6f3074134d2785dadc87ab8c26939acdcb2be3b569931f0da297a75d2`.
The source remains in external dataset storage. This closes the bounded field
custody check for this source. R-008 method completeness and overall R-009
release acceptance remain separate gates.
