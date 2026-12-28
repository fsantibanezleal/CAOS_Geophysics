# M04 fresh acquisition diagnostic, version 1

## Question and scope

Can a bounded scalar induced model predict withheld measurements when its physical
assumption is true, and what changes under remanence or an incorrect field? This
is a prospective synthetic diagnostic, not a field qualification or a replacement
for the M04 production solver, sparse selection, or sealed S2 acceptance. Existing
S2 results remain sealed and unchanged. No S2 observations, scores, truth or
models enter this experiment. No parameter is selected on the withheld rows.

## Frozen design

The script declares a new ENU mesh, 12 parallel lines with varying heights,
and two separated groups of magnetized cells. Lines 2 and 9 are withheld in
their entirety before generating values; all other lines are training only.
Choclo 0.3.2 directly evaluates each physical prism with magnetization in A/m;
the fitted Jacobian is from the production SimPEG/Geoana operator. The positive
control has exactly representable geometry, uniform known field and bounded
susceptibility. The paired remanence control adds a fixed nonparallel
magnetization to one body. The wrong-field control uses the same physical data
as the positive control but declares a rotated field to the inverse. A common
PCG64 noise realization (seed 817231, SD 0.2 nT) isolates these changes.
Only scalar linear TMI is evaluated. The model has no remanence parameters.

Fit each case once on training rows with SciPy BVLS, 0 <= chi <= 0.1, no
regularization, tolerance 1e-12 and at most 500 iterations. This convex diagnostic
removes regularization and optimizer schedule as explanations for a large training
misfit; it is not the production M04 objective or a claim of unique recovery.
Report independent projected gradient, solver status, training and withheld RMS,
noise-normalized RMS, and a zero-model baseline. Require successful finite
bounded solution and projected gradient <= 1e-7 in the script's scaled objective.
The positive control must reach withheld RMS <= 3 noise SD for the comparison
to be interpretable. For each negative, withheld RMS > 3 SD is a diagnostic
failure; otherwise record that this design did not distinguish it. The 3 SD
threshold is a declared practical screen, not a calibrated hypothesis test.
Failure cannot uniquely identify its cause in field data. A low residual cannot
exclude remanence or a wrong field. Failed solver certificates make the case
inconclusive. No retry, threshold change or tuning follows inspection.

## Field qualification and execution

The existing Frenchman Flat inventory is authentic field data but lacks
independently established observation uncertainty and has published remanence;
its reserved profiles have no predictive score. It is not an eligible induced
validation acquisition. A future field test requires independently documented
sensor geometry, datum, field and correction lineage, reuse rights, noise
covariance and a prospectively reserved acquisition. No geological truth is
inferred here. This experiment cannot close MI-419.

Run `python -B scripts/run_m04_fresh_acquisition.py --output NEW_DIRECTORY`
with the pinned pipeline environment and one numerical thread. The output must
be a new directory outside the checkout, under the session temporary root.
The script creates a write-once design receipt before generation and a result
receipt with source hashes, versions, row identities and metrics. Preserve failed
or interrupted generations. No sealed S2 ledger is accessed. Source hashes bind
the actual implementation; results are synthetic and do not certify production
or deployment acceptance.

References: [SciPy 1.15.2 BVLS](https://docs.scipy.org/doc/scipy-1.15.2/reference/generated/scipy.optimize.lsq_linear.html),
[Choclo prism API](https://www.fatiando.org/choclo/latest/api/generated/choclo.prism.magnetic_field.html).
