# M04 development acquisition comparison

Vertical refinement improved the previous control while validation error
remained above the noise scale. Its validation lines lay between or beyond
training lines. A single controlled comparison tests whether bracketing
those lines with nearby observations improves prediction.

Use a new authored synthetic acquisition with two off-grid bodies and seed
963421. Hold the 384-cell vertical mesh, field, beta 1, bounds, physical
length scales and noise SD 0.3 nT fixed. Both designs have 160 training and
80 validation observations. The baseline training line coordinates are
0, 1, 3, 4, 6, 7, 9, 10 in units of the 145 m line spacing. The alternative
uses 1.5, 2.5, 4.5, 5.5, 7.5, 8.5, 10.5, 11.5. Validation lines remain at
2, 5, 8, 11. Both designs use the same along-line locations and heights.
Paired random noise is used at corresponding training sample positions.
Validation observations are identical in both designs.

The alternative tests spatial support around the validation lines. This
geometry is known in the experiment. An actual survey may not permit
relocation or have known future validation locations. The experiment changes
acquisition geometry and therefore cannot repair the retained ENU1 data.

Use the existing bounded diagnostic L2 solver with the original 1e-12
normalized KKT limit. Report both fits, clean and noisy validation RMS,
training RMS, per-line validation errors and resource use. Verify the
saved models through the production forward operator and an independent
face penalty calculation. Preserve failures and all original thresholds.
There is no outer partition, search over line positions or beta selection.
Production adoption would require a separately reviewed acquisition design
and fresh acceptance evidence.
