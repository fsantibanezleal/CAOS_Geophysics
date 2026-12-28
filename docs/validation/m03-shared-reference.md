# Shared magnetic base-reference uncertainty

The correction workflow optionally propagates one common base-reference error
to the mean. Other channel errors are assumed independent across rows. For N
observations, the independent contribution to the mean variance is
sum(s_total² + s_base² + s_main²) / N². The common reference contributes
s_reference² without division by N. All rows must declare the same reference
value and standard deviation. This model does not cover correlated base
measurements, main-field errors or temporal interpolation covariance.

The browser displays the common-reference result and the independent-marginal
comparison. The native correction CLI accepts `--shared-base-reference` to
include the calculation in its receipt. Focused tests cover the analytic
two-observation result and inconsistent reference declarations.
