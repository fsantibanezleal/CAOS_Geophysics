# Frenchman Flat analytic-signal source-shape fits

**Research checked:** 2026-12-15
**Scope:** local two-dimensional ideal-shape fits applied to the browser's continued profile analytic-signal amplitude. This record does not describe PDEPTH internals or establish field-source truth.

## Theory and implemented quantity

For an isolated ideal two-dimensional magnetic contact, the analytic-signal amplitude has the profile form

\[
 A_c(s)=\frac{a_c}{\sqrt{h^2+(s-c)^2}},
\]

while a thin sheet has the distinct form

\[
 A_s(s)=\frac{a_s}{h^2+(s-c)^2}.
\]

Here \(s\) is distance along the measured profile, \(c\) is the local source-axis location, and \(h=|z_s-z_p|\) is the **absolute vertical separation** between source axis and the observation plane where the analytic signal was calculated. Since the amplitude depends on \(h^2\), it cannot determine whether the source is above or below that plane. It is not a signed depth, depth below ground, or a geological pick. The unknown positive amplitude coefficient absorbs magnetization and geometry factors. The forms follow the 2D analytic-signal treatment of Nabighian and the ideal contact/sheet expressions summarized in the technical sources. A published USGS workflow uses least-squares fitting to the 2D analytic-signal equation for minimum depths under a thick-source assumption; that source-specific workflow is different from this bounded local screening fit and does not establish that a field anomaly is an isolated contact. [Nabighian (1972)](https://doi.org/10.1190/1.1440276), [USGS OFR 02-98](https://pubs.usgs.gov/of/2002/0098/intro.htm), [Phillips (2000)](https://doi.org/10.1190/1.1816078).

The app first computes \(A(s)=\sqrt{(\partial T/\partial s)^2+(\partial T/\partial z)^2}\) after resampling, detrending, tapering and the selected Fourier upward continuation. For each detected local maximum, it fits each ideal shape independently over the configured odd-sample window. The observation-window center is the peak sample. The candidate source center is searched within half a sample interval around it. Absolute separation is first searched over 128 logarithmically spaced values from \(0.2\Delta s\) to three half-window widths; three bounded 9-by-9 local refinements then reduce grid quantization. For each separation/center pair, the positive amplitude coefficient and a constant local offset are solved by linear least squares; the pair with minimum residual sum of squares is retained. The fit therefore eliminates the two linear parameters and searches only the two geometric parameters.

For observations \(y_i\), ideal shape \(q_i(h,c)\), and an additive local offset \(b\), the conditional fit is

\[
 (\hat a,\hat b)=\arg\min_{a>0,b}\sum_i[y_i-aq_i(h,c)-b]^2.
\]

The UI reports normalized RMSE \(\sqrt{\mathrm{SSE}/\sum_i y_i^2}\) and \(R^2=1-\mathrm{SSE}/\sum_i(y_i-\bar y)^2\). These describe agreement with this local shape under the selected window; they are not confidence intervals, uncertainty estimates, evidence of source uniqueness, or measures of geological accuracy. No model-selection threshold is imposed. The two fits are displayed side by side so the user can inspect their distinct residuals rather than receiving a silent geometry classification.

## Assumptions and interpretation

- One isolated, two-dimensional source dominates each fitting window; the profile is sufficiently close to a perpendicular crossing for the ideal shape to be meaningful.
- The local observation plane, continuation transfer and source channel are the ones stated in the run receipt. The reported \(h\) is an absolute vertical separation from that continued plane. Its sign is unidentifiable from the amplitude, so it is not a source depth relative to the plane, ground, sea level, a flight datum or a geological top.
- The field is adequately represented by the computed profile analytic-signal amplitude. Finite survey length, the taper, continuation, irregular sampling, overlapping sources, remanence, source dip/thickness and three-dimensional bodies can distort the shape.
- The additive local offset handles a local floor only; it does not make a multi-source model. Scale is constrained positive.
- A fit on either separation-grid endpoint has no resolved separation and returns a blank value with a separation-bound flag. A center-grid endpoint retains the conditional separation but is flagged as center-bound. Missing values, a window outside segment support or a numerically flat window produce an unresolved fit.
- The separation grid is deliberately finite and coarse. This is a transparent screening fit, not a substitute for a bounded continuous inversion with uncertainty propagation. No calibrated error law is available for Frenchman Flat line A.

Phillips' comparison emphasizes that analytic-signal contact locations and source-parameter estimates depend on source geometry and that analytic-signal methods can be more noise-sensitive than horizontal-gradient methods. These fits are therefore kept as local model diagnostics and are not named PDEPTH, do not reproduce its reported solution ledger, and do not turn candidates into geological contacts. The underlying Frenchman Flat report says its ground traverse is less reliable for depth than surveys with known strike. The measured data are not a synthetic truth set.

## Implementation choices and performance contract

| Concern | Choice | Alternatives and limit |
|---|---|---|
| Geometry | Fit isolated 2D contact and thin-sheet shapes separately | A generalized structural-index model or 3D body fit could be considered, but needs a declared source family, identifiable parameters and matched validation data. |
| Solver | Deterministic bounded log-separation / center grid with analytically eliminated scale and offset | Continuous bounded nonlinear least squares can refine a fit, but has initialization and local-minimum behavior and would require a distinct acceptance comparison. No arbitrary nonlinear optimizer is hidden in this screen. |
| Runtime | Existing client-side Web Worker; no server upload or new dependency | Python/SciPy, native code, GPU and WebGPU add dispatch/setup and data-transfer costs for a few local scalar fits. No measurement currently supports those costs. |
| Output | Side-by-side candidate absolute plane separation, center, normalized RMSE, \(R^2\) and boundary flags; CSV includes peak-row metrics and source hashes | An automatic winner or hard fit-quality threshold would imply calibration/accuracy evidence that is not available. |
| Missingness | Any absent/nonfinite local sample invalidates that fit; segment edges are not padded | Interpolating over gaps would invent profile support and change the fitted shape. |

The per-fit search performs at most \((128\times13+3\times9\times9)\times51\) sample evaluations for each geometry (about 195,000 sample evaluations for both geometries at the maximum window). It uses bounded in-memory arrays and no persistent workspace. Full-profile browser latency is checked on representative measured lines after this change; a unit test is not a physical-device latency claim.

## Falsification and acceptance checks

1. Exact contact and sheet equations with varied absolute separation, center, positive scale and additive offset must recover their known separation/center within grid resolution and yield lower residual than the wrong shape; repeat after unit scaling and amplitude scaling to expose dimensional tolerances.
2. Constant, nonpositive-amplitude, missing-window and edge-truncated inputs must not yield an apparently resolved separation.
3. Perturb samples with seeded noise and superpose a second source; retain the bias, residual and bound rates. A low residual on a single-source generated profile is an inverse-crime control, not field validation.
4. Recompute source-bound measured line A for each continuation height/window and preserve boundary rates, separation distributions and fit residuals. Do not compare these local fits as if they were provider PDEPTH picks.
5. Measure worker runtime and peak memory for complete supported lines on physical desktop and mobile-class devices before any interaction budget is claimed. If the local peak count causes unbounded delay, cap or defer fitting explicitly while keeping the underlying amplitude series intact.

## Persisted references

- Nabighian, M. N. (1972), *The analytic signal of two-dimensional magnetic bodies with polygonal cross-section: its properties and use for automated anomaly interpretation*, Geophysics 37(3), 507–517. [DOI](https://doi.org/10.1190/1.1440276).
- Phillips, J. D. (2000), *Locating magnetic contacts: a comparison of the horizontal gradient, analytic signal, and local wavenumber methods*. [DOI](https://doi.org/10.1190/1.1816078).
- Phillips, J. D. (2002), USGS Open-File Report 02-98, analytic-signal least-squares depth workflow and thick-source/minimum-depth premise. [USGS report](https://pubs.usgs.gov/of/2002/0098/intro.htm).
- Phillips, J. D. et al. (2014), USGS Open-File Report 2014-1187, Frenchman Flat magnetic survey and its limitations. [Report PDF](https://pubs.usgs.gov/of/2014/1187/pdf/USGS-474-216.pdf).
