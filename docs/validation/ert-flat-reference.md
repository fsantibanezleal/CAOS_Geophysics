# Supplied ERT horizontal reference

The local profile QC instrument (`/app?instrument=profile-qc`) adds a solver-free horizontal halfspace reference after the canonical `.ohm` parser accepts the original. It retains original row identities and signed resistance. The selected row is linked to the electrode inspection. The acquisition-space plot uses AB midpoint and horizontal AB span. It does not estimate depth.

For horizontal distances in metres, `k = 2π / (1/rAM - 1/rAN - 1/rBM + 1/rBN)` and `rho_a = k R`. This is the same horizontal reference equation as `flat_halfspace_factors` in `data-pipeline/ert.py`. The reference ignores surveyed elevation. It does not substitute for the numerical topographic factors used in the inverse. Negative resistance remains signed. Degenerate or nonfinite factors are marked unavailable, and the export retains every row.

The JSON QC receipt includes `flat_reference` only for ERT, with a versioned schema, formula, explicit non-inversion and no-topography flags, and per-row factors and apparent resistivities. It remains bound to the original SHA-256 in the enclosing receipt. The plot displays at most approximately 1,500 evenly indexed rows plus the selected row; the export retains all rows.

Focused tests cover the analytic Wenner factor, reciprocal geometry, nonuniform horizontal spacing, signed values and invalid inputs. The existing profile QC browser journey checks the linked view and exported reference. The reference provides no geological truth, measured uncertainty or inversion eligibility.
