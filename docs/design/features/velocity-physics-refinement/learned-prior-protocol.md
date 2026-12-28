# Learned-prior operator-matched experiment

The matched nullspace control cannot change the predicted linear observations.
We test a different mechanism that permits a controlled change in those data.
The inverse adds gamma times squared distance to the learned slowness estimate
to the classical quadratic objective, retaining the same physical bounds and
regularization. The independent synthetic quadrature operator is used by both
methods. The learned estimate uses the existing checkpoint and observed picks.

Select lambda on calibration with the classical solver. Select gamma from
0, 0.001, 0.01, 0.1, 1, 10, 100 on the same calibration cohort, minimizing
the mean of the two error ratios among candidates below one on both. If none
qualifies, use gamma zero. Freeze before generating the four fresh test cohorts.
Seed bases are 817001, 827001, 837001, 847001 and 857001. The original counts,
families and layouts are retained. Require both joint ratios below one.
This is a bounded synthetic hypothesis with known Q. No field or novelty claim
follows from a favorable result. Preserve all failed comparisons.
