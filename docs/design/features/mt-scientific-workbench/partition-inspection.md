# M06 partition inspection

The Holdout & controls view shows component WRMS separately for training and
held-out frequencies. It uses the returned final XY prediction, the original
per-component marginal SD and the frozen mask. The sign-corrected −YX curve is
compared with that same prediction and was not fitted. XY scores reproduce the
returned training and holdout metrics. Combining the two −YX partition scores
with their frequency counts reproduces the returned all-frequency metric.

The largest frequency score is the complex standardized residual magnitude
divided by √2. Selecting its frequency opens the signed residual view at that
frequency. Equal scores select the first frequency in the returned order.
An empty partition has no score or selectable frequency.

This is an inspection of the existing result, available in English and Spanish.
It does not change the fit, selection, holdout, uncertainty or admission. M05
has no inverse and does not show these diagnostics. These marginal-error scores
do not establish geological truth or independent-station validation.
