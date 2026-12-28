# Paired M06 bootstrap inspection

The authenticated scientific instrument's conditional-interval view includes
a paired layer plot for two-layer results. Each point uses both resistivities
from the same successful bootstrap draw. The selected final model is marked
with a cross. A keyboard-accessible seed selector exposes the exact pair.
Halfspace results retain the existing one-layer inspection.

The descriptive covariance and Pearson correlation use natural logarithms of
resistivity divided by 1 Ω m, with sample covariance normalized by N−1.
Correlation is undefined for a constant layer. Fewer than two successful
draws produce no covariance or correlation. Failed draws remain listed in the
existing failure table.

These quantities describe successful draws under the returned fixed geometry,
noise law, bounds and conditioning. They do not establish geological covariance,
global identifiability or simultaneous coverage. No fit or admission is changed.
