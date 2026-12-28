# M04 development mesh diagnostic

The retained ENU1 development fit has a validation RMS of 3.7583 nT against
0.3 nT noise. Its residuals vary by line. The earlier independent on-grid
and off-grid experiment found substantial error from representing off-grid
prisms with cell averages. This motivates a mesh resolution experiment.

The [diagnostic](../../../../scripts/experiment_m04_development_mesh.py)
uses a new authored acquisition, new off-grid bodies and seed 826471.
Complete lines 2, 5, 8 and 11 are development validation. The remaining
eight lines are training. No historical observations, models or outer
scores enter the experiment. There is no outer partition in this diagnostic.

Compare the original 192 cells with a vertical split (384 cells) and a
horizontal split in both directions (768 cells). All meshes cover the same
physical domain. Use the same physical field, receivers, observations,
susceptibility bounds, q scaling, reference, beta 1 and physical length
scales. Recompute the volume and active face quadrature for each mesh.
Direct Choclo prism fields generate the observations and independent mesh
Jacobian. A bounded SciPy least squares solve provides a diagnostic L2
fit. This solver is not the accepted M04 production optimizer.

Report training and validation RMS, standardized misfit, clean synthetic
validation RMS, the model penalty, projected KKT and runtime for every
mesh. The original normalized KKT limit is 1e-12. A failed certificate
remains a failure. Improvement relative to the coarse mesh is exploratory
and does not establish field validity or satisfy the original noise screen.
No beta search or validation based mesh selection is performed. Refinement
would require a separate reviewed production design and fresh acceptance
evidence before any change to the frozen method.

## Numerical correction

The first run retained in the version 1 directory reported two KKT failures.
Inspection found BVLS marked active bounds with values as small as 1e-19
above zero. The strict active-set check treated these as interior variables.
The corrected runner restores only bounds marked active by BVLS, rejects any
projection over 1e-12 in q units and recomputes the original gradient.
This follows the existing M04 bound roundoff policy. The original run remains
available. The same control is replayed with unchanged observations and
scientific settings.
