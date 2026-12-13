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

The older implementation's statement that it did not implement a “minimum-five-solution rule” was inaccurate. PDEPTH documentation gives a configurable minimum and its example is three. The implementation does not cluster roots at all, so no minimum cluster population is applied. This correction does not alter prior computed candidates; it narrows the comparability claim.

## Evidence and limits

- Hansen and Simmonds (1993) introduce the analytic-signal reformulation for multiple source bodies and identify linear least squares followed by a complex polynomial root solve as the computational structure. [DOI: 10.1190/1.1443394](https://doi.org/10.1190/1.1443394).
- Phillips (2018) documents PDEPTH's user workflow, parameter interpretation, output conventions and the fact that all PDEPTH source-property/dip estimators assume induced magnetization. [USGS TM 7-C17](https://doi.org/10.3133/tm7C17), [full manual](https://pubs.usgs.gov/tm/07/c17/tm7c17.pdf).
- An openly accessible paper states the analytic-signal and multi-contact equations and notes QR decomposition for the least-squares coefficient solve; it also describes use of singular values to help select source count. It is a secondary account of the Hansen–Simmonds method, not a substitute for the primary paper. [GJI 128 (1997), 605–616](https://academic.oup.com/gji/article/128/3/605/5127470).
- The Frenchman Flat ground survey is irregular, sparse in places and described by the original USGS report as less reliable for depth than surveys with known strike; the report cautions that errors can exceed 20%. [USGS OFR 2014-1187](https://pubs.usgs.gov/of/2014/1187/pdf/USGS-474-216.pdf).

These sources justify implementing the disclosed contact model and studying conditioning/sensitivity. They do not give an independent truth model for the traverse or establish that the complex analytic-signal contact assumptions hold there. Neither the original MSW article's abstract nor the PDEPTH manual provides the PDEPTH implementation source, so matching its exact numerical choices or claiming output parity is not justified.

## Component choices and alternatives

| Component | Selected | Alternatives considered | Reason and remaining validation |
|---|---|---|---|
| Coefficient fit | Complex least-squares solve on centered/scaled coordinates, with rank, singular-value condition, and equation residual retained | Normal equations; unscaled solve; QR/SVD backend selection | Avoids explicitly squaring the condition number and reduces coordinate magnitude effects. A QR/SVD algorithm comparison is still needed. |
| Pole recovery | Polynomial roots from the fitted denominator coefficients | Direct nonlinear fit of physical poles/residues; companion eigenproblem from another library | Matches the published formulation. Root sensitivity to coefficient perturbations is a known risk; independent physical-parameter fitting remains an open gate. |
| Backend | NumPy CPU in Python; same canonical source in client-side Pyodide/NumPy for the small windows | GPU, Rust/C++ native extension, browser WebGPU/WASM kernels | Each solve is a small dense complex system plus a degree-at-most-10 polynomial. No measured evidence supports GPU transfer/setup or a custom compiled kernel as beneficial. A real end-to-end benchmark is required before changing backend. |
| Browser execution | Cancellable Web Worker, bounded input/window counts; source data remain local | Server-side service; main-thread solve; upload of the profile | Protects interaction and keeps private profile input local. Cold runtime CDN cost and physical-device memory remain unqualified. |
| Candidate interpretation | Preserve all positive-depth unclustered roots and rejection counts | Apply PDEPTH 15%-of-depth cluster and minimum-count rules without exact reproduction evidence | No unjustified filtering into apparent geology. Exact PDEPTH parity is explicitly out of scope without reference implementation and fixtures. |

## Required falsification/acceptance experiments

1. Exact synthetic contacts across one to three sources, coordinate transformations and noise; assess location/depth/residue error independently of the solver's equation residual.
2. Source-count, stride, window offset, edge and noise sensitivity on the source-bound Frenchman export; report accepted/rejected windows and candidate distributions, retaining every failure.
3. Independent physical-pole nonlinear inversion on exact synthetic signals, with fixed seeded initializations and a scale-aware stopping rule; do not initialize only from the MSW output.
4. Cross-runtime browser/native parity on the same exported arrays and fixed tolerances; this checks implementation/runtime consistency only.
5. End-to-end browser worker cold/warm time and memory on physical device classes; the WASM heap and desktop viewport do not stand in for process memory or mobile-device qualification.
6. Independent field-method accuracy remains untestable without a compatible survey, source geometry or held-out ground truth. A low reconstruction residual is not depth accuracy.

## Implementation and validation pointers

Canonical solver: `data-pipeline/magnetic_profile_msw.py`. Browser caller: `frontend/src/workers/frenchman-msw.worker.ts`. Source-bound CLI: `data-pipeline/magnetic_profile_msw_cli.py`. Browser/native parity tool: `scripts/compare_msw_candidate_exports.py`. Results and exact array digests: `docs/validation/frenchman-msw-browser-2026-12-13.json`. The still-open sensitivity/independent-inversion tasks are listed in `tasks.md`.
