# Multiple-source Werner method: research record

**Research checked:** 2026-12-13
**Scope:** analytic-signal multiple-source Werner (MSW) contact formulation, its PDEPTH workflow, and the numerical implementation used for Frenchman Flat traverse A.

## Verified formulation

For a two-dimensional potential-field profile, define the complex analytic signal as

\[
A(x,z)=\frac{\partial T}{\partial z}+i\frac{\partial T}{\partial x}.
\]

Under the isolated dipping-contact model, the field at an observation plane can be written

\[
A(x)=\frac{\alpha_1}{x-x_1-i z_1}.
\]

For \(n\) contacts, linear superposition gives

\[
A(x)=\sum_{j=1}^{n}\frac{\alpha_j}{x-x_j-i z_j}.
\]

Clearing the denominator yields a linear least-squares system in polynomial coefficients. Its denominator polynomial roots encode contact position and depth. The USGS manual says the PDEPTH MSW UI uses 22 data values for every running window, with longer selected window settings skipping observations to focus on deeper sources. It exposes clustering radius as percent of depth, minimum cluster population, number of edges, solution type, and individual-solution display. The documented example uses a 15% radius and a minimum of three solutions. Consequently, “22 points” in this implementation is a count of selected observations; it does not reproduce PDEPTH's window-length/skip convention, clustering or presentation workflow.

The Frenchman report's specific MSW result uses a minimum cluster population of five, as described in the feature guide. The general PDEPTH manual documents this as a configurable parameter and its example uses three. These describe a survey-specific analysis versus a general UI example; neither is a universal default. The app now preserves raw roots and adds a separate, explicitly reconstructed connected-component summary with the report's five-root flag; it does not assert PDEPTH cluster parity.

## Evidence and limits

- Hansen and Simmonds (1993) introduce the analytic-signal reformulation for multiple source bodies and identify linear least squares followed by a complex polynomial root solve as the computational structure. [DOI: 10.1190/1.1443394](https://doi.org/10.1190/1.1443394).
- Phillips (2018) documents PDEPTH's user workflow, parameter interpretation, output conventions and the fact that all PDEPTH source-property/dip estimators assume induced magnetization. [USGS TM 7-C17](https://doi.org/10.3133/tm7C17), [full manual](https://pubs.usgs.gov/tm/07/c17/tm7c17.pdf).
- An openly accessible paper states the analytic-signal and multi-contact equations and notes QR decomposition for the least-squares coefficient solve; it also describes use of singular values to help select source count. It is a secondary account of the Hansen–Simmonds method, not a substitute for the primary paper. [GJI 128 (1997), 605–616](https://academic.oup.com/gji/article/128/3/605/5127470).
- Golub and Pereyra review variable projection for separable nonlinear least-squares problems, where the conditionally linear parameters are eliminated while nonlinear parameters are optimized. [DOI: 10.1088/0266-5611/19/2/201](https://doi.org/10.1088/0266-5611/19/2/201). SciPy documents bounded trust-region `least_squares` and the real-vector wrapping required for complex residuals. [SciPy API](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html).
- The Frenchman Flat ground survey is irregular, sparse in places and described by the original USGS report as less reliable for depth than surveys with known strike; the report cautions that errors can exceed 20%. [USGS OFR 2014-1187](https://pubs.usgs.gov/of/2014/1187/pdf/USGS-474-216.pdf).

These sources justify implementing the disclosed contact model and studying conditioning/sensitivity. They do not give an independent truth model for the traverse or establish that the complex analytic-signal contact assumptions hold there. Neither the original MSW article's abstract nor the PDEPTH manual provides the PDEPTH implementation source, so matching its exact numerical choices or claiming output parity is not justified.

## Component choices and alternatives

| Component | Selected | Alternatives considered | Reason and remaining validation |
|---|---|---|---|
| Coefficient fit | Complex least-squares solve on centered/scaled coordinates, with rank, singular-value condition, and equation residual retained | Normal equations; unscaled solve; QR/SVD backend selection | Avoids explicitly squaring the condition number and reduces coordinate magnitude effects. A QR/SVD algorithm comparison is still needed. |
| Pole recovery | Polynomial roots from the fitted denominator coefficients | Direct nonlinear fit of physical poles/residues; companion eigenproblem from another library | Matches the published formulation. Root sensitivity to coefficient perturbations is a known risk; independent physical-parameter fitting remains an open gate. |
| Backend | NumPy CPU in Python; same canonical source in client-side Pyodide/NumPy for the small windows | GPU, Rust/C++ native extension, browser WebGPU/WASM kernels | Each solve is a small dense complex system plus a degree-at-most-10 polynomial. No measured evidence supports GPU transfer/setup or a custom compiled kernel as beneficial. A real end-to-end benchmark is required before changing backend. |
| Browser execution | Cancellable Web Worker, bounded input/window counts; source data remain local | Server-side service; main-thread solve; upload of the profile | Protects interaction and keeps private profile input local. Cold runtime CDN cost and physical-device memory remain unqualified. |
| Candidate interpretation | Preserve all positive-depth raw roots and rejection counts; add a separate disclosed connected-component support summary | Apply undocumented PDEPTH internals or silently discard low-population roots | Avoid unjustified geological picks. The 15%-radius/five-root summary is report-parameter reconstruction only; exact PDEPTH parity remains unproven. |

## Independent numerical comparison

The original MSW path solves a linear coefficient system and extracts poles as polynomial roots. The independent baseline instead parameterizes physical poles \(w_j=u_j+i v_j\) directly. At each nonlinear iterate it constructs

\[
\Phi_{ij}(u,v)=\frac{1}{t_i-u_j-i v_j},\qquad
\hat{\boldsymbol\alpha}(u,v)=\arg\min_{\boldsymbol\alpha}\|\Phi(u,v)\boldsymbol\alpha-\mathbf y\|_2,
\]

then minimizes the real and imaginary parts of the projected residual over the bounded real pole coordinates. This is a separable nonlinear least-squares / variable-projection construction: residues are linear conditional on poles, while the pole locations are nonlinear. It is a competing numerical baseline, not a new geophysical forward model.

The offline implementation uses SciPy's bounded trust-region least-squares method, deterministic multi-start pole locations, centered/scaled distance, and retained per-start convergence/cost/optimality. It reports the best objective even if its optimizer did not converge, with convergence kept explicit. The optional dependency is isolated in `data-pipeline/requirements-m03-validation.txt`; it is not loaded by the browser or the product's base processing requirements. SciPy requires complex-valued residuals be represented as a real-valued residual vector, which the baseline does by concatenating real and imaginary components.

The tradeoff is material: direct pole fitting avoids the polynomial coefficient-to-root perturbation step but introduces a nonconvex bounded optimization, initialization dependence, local minima and greater runtime. The polynomial-root method is compact and faithful to the published algebra but polynomial roots can be sensitive to coefficient perturbations. Neither method is inherently the truth. The direct method is intentionally a synthetic cross-check only until sensitivity, resource and independent field data are suitable.

## Frenchman report-parameter reconstruction

OFR 2014-1187 reports 175-point moving windows, three sheet solutions per window, clustering radius 15% of depth, and a minimum of five solutions. The browser now exposes 175 selected observations and the 1–3 source count; stride explicitly controls both selected-row spacing and window advance. The earlier 22-observation setting remains available as a compact scan and is not labeled the report setup. Both paths are capped before worker startup at 10,000 windows.

The report does not publish PDEPTH's clustering implementation. The app therefore uses a reproducible graph convention: roots (i,j) are linked when their Euclidean separation in ((x,z)) is at most (0.15\min(z_i,z_j)), and connected components define groups. Each group reports arithmetic-mean (x,z), member count, full horizontal and vertical spans, and whether the count reaches five. This radius convention makes the depth scaling symmetric for a pair. Connected components may chain through intermediate roots, so the span can exceed a single pair radius; the app explains this and preserves every group, including singletons and groups below five. It does not infer dips or convert centroids to contacts.

The implementation sorts by positive depth and compares only pairs whose depth difference could satisfy the declared radius, then uses union-find for component assembly. A hard 2,000,000-pair comparison limit and a 30,000-root limit reject pathological scans. These are resource limits, not geophysical thresholds. Focused adversarial tests cover a supported component, singleton preservation, spans/centroid values, nonpositive depth, invalid radius and pair-cap failure. The actual traverse-A 175-observation browser run and native replay are bound in [the validation receipt](../../../validation/frenchman-msw-report-window-2026-12-13.json): all 579 clusters and 3,369 member roots agree; maximum centroid/span difference is below (3.1\times10^{-11}) m. This is cross-runtime parity for the same canonical implementation, not independent-method agreement. Exact PDEPTH clustering, provider-pick parity and geological accuracy remain unvalidated.

The local CLI accepts the same settings and can emit the cluster summary as a second source-bound CSV:

```powershell
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_profile_msw_cli.py `
  frenchman-traverse-A-analytic-signal.csv frenchman-A-roots.csv `
  --source-count 3 --stride 16 --window-samples 175 `
  --clusters-output frenchman-A-clusters.csv
```

## Required falsification/acceptance experiments

1. Exact synthetic contacts across one to three sources, coordinate transformations and noise; assess location/depth/residue error independently of the solver's equation residual.
2. Source-count, stride, window offset, edge and noise sensitivity on the source-bound Frenchman export; report accepted/rejected windows and candidate distributions, retaining every failure.
3. Independent physical-pole nonlinear inversion on exact synthetic signals, with fixed seeded initializations and a scale-aware stopping rule; do not initialize only from the MSW output.
4. Cross-runtime browser/native parity on the same exported arrays and fixed tolerances; this checks implementation/runtime consistency only.
5. End-to-end browser worker cold/warm time and memory on physical device classes; the WASM heap and desktop viewport do not stand in for process memory or mobile-device qualification.
6. Independent field-method accuracy remains untestable without a compatible survey, source geometry or held-out ground truth. A low reconstruction residual is not depth accuracy.

The synthetic comparison runner evaluates 1, 2 and 3 contacts, one exact and five independently seeded 2%-complex-RMS noise realizations per count, comparing both methods against known locations and depths. The exact data are generated and inverted with the same ideal contact equation (an inverse-crime limitation); noise replicates do not remove that limitation.

## Implementation and validation pointers

Canonical solver: `data-pipeline/magnetic_profile_msw.py`. Browser caller: `frontend/src/workers/frenchman-msw.worker.ts`. Source-bound CLI: `data-pipeline/magnetic_profile_msw_cli.py`. Browser/native parity tool: `scripts/compare_msw_candidate_exports.py`. Results and exact array digests: `docs/validation/frenchman-msw-browser-2026-12-13.json`. The still-open sensitivity/independent-inversion tasks are listed in `tasks.md`.
