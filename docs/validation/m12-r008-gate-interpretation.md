# M12 and R-008 acceptance boundary

R-008 requires complete M01–M13 verticals with named tests, limitations and
result artifacts. The M-12 row in the SDD requires reproducible checkpoints,
splits and predictions and both joint-OOD ratios, including the current failure.
It also requires separate identification of MIMIR oracle-selected reproduction
and observation-only source-group holdout, untouched-test metrics, native
operator mismatch reporting and the pinned classical control for comparisons.
Neither source reproduction nor smoke runs count as acceptance.

The CPU velocity receipt reports learned/classical ratios of 5.61566 for
velocity and 12.23116 for independent oracle time. Both exceed one. The
negative outcome limits any held-out superiority claim and must remain visible.
It does not by itself violate the M-12 wording, which explicitly requires
reporting the failure. The feature's VEL-06 rule likewise requires both
improvements for an advantage claim. The BS-1 gate has its own strict
two-ratio rule and cannot inherit acceptance from M-12.

The paired MIMIR analysis is descriptive and separate from the bounded
velocity checkpoint. Its FMM comparison and straight-ray diagnostic have
different purposes. Neither the paired analysis nor the later negative
spectral and stationarity studies establishes full release acceptance.
R-008 still requires the other verticals and their actual gates. Structural
gate presence alone is insufficient.

Run the stored-evidence consistency check from the product root

```powershell
python -B scripts/check_m12_receipt_consistency.py models/experimental/m12-velocity-cpu-20260928
```

This checks the source and checkpoint hashes, split manifests, per-record
aggregates, groups, validation threshold, detection counts, ratios and verdict.
It does not execute inference or prove independent scientific correctness.
The named checkpoint replay test remains necessary for prediction reproduction.
The check does not modify the frozen source, receipt or scientific thresholds.
