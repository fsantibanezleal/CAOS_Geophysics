# ENU1 vertical refinement on existing development rows

The previous synthetic controls support testing vertical resolution and
spatial support. Existing ENU1 receiver positions cannot be relocated.
One remaining feasible comparison uses the retained ENU1 fold and splits
each vertical cell in two. The 192-cell production result is the baseline.
The candidate uses 384 cells over the same physical domain.

Use the original fold 0 fit and validation rows, beta 1, susceptibility
bounds, zero reference, physical length scales and 0.3 nT SD. Fit only the
144 training observations. Score the 72 previously inspected development
validation observations once for the fixed candidate. The bounded parser
scans the complete request, but only the selected values enter numerical
arrays. No outer score, selection, truth or new split is used.

This is an exploratory comparison on reused development data. It cannot
provide fresh independent acceptance evidence. The candidate uses the
existing diagnostic bounded least squares solver and the volume and face
penalty for the refined mesh. Recompute the original projected KKT with
the unchanged 1e-12 limit. Compare the Choclo predictions against the
production forward operator on the same selected rows. Preserve all results,
including any failure. Do not search other meshes, beta values or partitions.

Production adoption would require a reviewed mesh policy and fresh
acceptance evidence. The current frozen M04 contract remains in force.
