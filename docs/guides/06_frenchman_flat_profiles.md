# Frenchman Flat measured magnetic profiles

## Scope and scientific question

This case exposes the USGS ground survey as measured profiles and evaluates whether its reported magnetic channels close numerically. The immediate question is: **do the observed total field, base-station field, and provider's observed-minus-base channel agree at the precision represented by the source file, and what spatial variation is actually sampled along each traverse?** The case does not assert that a field anomaly identifies one body or a unique subsurface boundary.

The source is Phillips, Burton, Curry-Elrod, and Drellack (2014), [USGS Open-File Report 2014-1187](https://doi.org/10.3133/ofr20141187), with the [official line archive](https://pubs.usgs.gov/of/2014/1187/downloads/FF_Mag_858_lines.xyz). The source file is 161,769,397 bytes with SHA-256 `637379fb0dbcdc51a2e93de0d4d6b3684c148069d9d2f00834f9a092961f25e6`. USGS material is reused with public-domain attribution; see the [USGS reuse guidance](https://www.usgs.gov/faqs/do-i-have-permission-use-imagesgraphsdata-usgs-publications).

## Survey and source channels

The archive has 622,185 records: 23 traverses named A through W and six connectors named AA, DD, FF, GG, OO, and RR. The source publishes NAD27 / UTM zone 11N coordinates in metres, separate elevation fields in US survey feet, sensor height in metres above ground, acquisition time and date, magnetometer total field `Mag_nT`, base-station total field `BaseMag_nT`, and `Diurnal_nT`. The report's Appendix A defines `Diurnal_nT` as observed minus base. Appendix B lists local field intensity 49,638 nT, declination 12.7 degrees east, and inclination 61.9 degrees down.

The importer retains every row and every channel, original archive line number, source line name, date-section marker, row-level date, and notes. A `*` remains a missing provider value. The two zero-valued absolute `Mag_nT` sentinels remain present and are flagged; neither is used in a physical range summary. Of 622,185 rows, 177,420 have a row date that differs from the enclosing date-section marker. Both values remain explicit because the source does not establish which representation should overwrite the other.

The browser release contains the compact, deterministic profile bundle at `data/derived/field/frenchman-flat/`. It is 22,552,956 bytes compressed across 29 complete profile CSVs. `overview.json` contains 6,340 source-order coordinate samples to draw the map; this is display decimation only. Selecting a traverse fetches that line's full CSV and accepts either the exact compressed representation or the exact decoded CSV representation. This handles static servers that transparently apply HTTP `Content-Encoding: gzip`; in both cases the corresponding pinned byte count and SHA-256 are checked before parsing. The browser then verifies row count and strictly increasing original source line numbers. A 15 MB uncompressed per-profile limit bounds the selected-profile response and parse allocation. The original 161 MB provider archive and the 118 MB normalized full-survey table stay in the configured external data root.

## Channel closure experiment

For each row with numeric values and a nonzero absolute total field, compute the independent residual

\[
  r_i = M_i - B_i - D_i,
\]

where \(M_i\) is `Mag_nT`, \(B_i\) is `BaseMag_nT`, and \(D_i\) is the reported `Diurnal_nT`. No source value is replaced by this recomputation. The experiment uses all 622,161 eligible rows from all profiles, without fitting, filtering, or selecting on the residual. The pinned result is mean signed residual \(3.9700\times10^{-5}\) nT, mean absolute residual 0.00227153 nT, maximum absolute residual 0.01000000001 nT, and 555,886 / 622,161 (89.35%) within 0.01 nT.

The 0.01 nT threshold reflects the decimal serialization resolution used for this diagnostic. It is not a provider uncertainty, instrument precision statement, survey accuracy estimate, or acceptance threshold for a geological interpretation. The residual distribution shows that the source channel identity is broadly consistent to its printed precision, with a measurable tail at the final decimal. The browser reports that tail instead of forcing a channel equality.

## Along-profile coordinate and derivative

For source rows \(i=0,\dots,N-1\), the displayed coordinate is cumulative Euclidean distance through consecutive published projected coordinates, in the original order:

\[
  s_0=0, \qquad s_i=s_{i-1}+\sqrt{(E_i-E_{i-1})^2+(N_i-N_{i-1})^2}.
\]

This follows a measured path; it does not replace a curved traverse with a straight profile axis. For field samples \(f_i\) at nonuniform distances with \(h_-=s_i-s_{i-1}>0\) and \(h_+=s_{i+1}-s_i>0\), the three-point Lagrange derivative at an interior point is

\[
 f'(s_i)=-\frac{h_+}{h_-(h_-+h_+)}f_{i-1}
 +\frac{h_+-h_-}{h_-h_+}f_i
 +\frac{h_-}{h_+(h_-+h_+)}f_{i+1}.
\]

The first and last points use the matching one-sided three-point Lagrange formulas. The implementation returns no value when a stencil contains a missing channel or repeated station position; it does not interpolate across that unsupported stencil. It returns \(d f/ds\) in nT/m. The derivative is directional along one traverse. It is not the two-dimensional Horizontal Gradient method, does not provide a vertical derivative, and cannot alone estimate source depth.

## Published interpretation methods and implementation boundary

The USGS report describes a larger profile interpretation chain. It upward continued profiles by 200 ft using Fourier filtering to reduce high-frequency noise. It then reports:

| Published method | Reported setup | Scientific limit stated in the report |
|---|---|---|
| Horizontal Gradient (HG) | 31-point peak and curvature windows on upward-continued reduced-to-pole and pseudogravity profiles | Contact solutions assume vertical dip and can plot downdip of the true contact. |
| Multiple-Source Werner (MSW) | 175-point moving windows; three sheet solutions per window; clusters use radius 15% of depth and retain at least five solutions | Many shallow solutions remain and some solutions plot above ground. |
| Analytic Signal (AS) | 31-point peak windows on upward-continued magnetic field and its horizontal derivative | Numerous shallow solutions occur in younger alluvium; amplitudes provide only crude magnetization-contrast evidence. |

The Frenchman workbench implements a source-bound browser-local 1D Fourier analytic-signal diagnostic and a Hansen–Simmonds polynomial-root MSW candidate scan. For MSW, users can select 22 or the report's 175 observations per window, a 1–3 source count, and the same explicit stride for selected observations and window advance. A preflight caps the scan at 10,000 windows. Every admitted window retains residual/conditioning evidence; rejected windows remain counted. Repeated roots are additionally summarized with an explicit connected-component rule: two roots link when their Euclidean distance in (profile distance, positive-down depth) is at most 15% of the shallower root depth. Component arithmetic centroids, coordinate spans, population, and the report's five-root support flag are exported. All below-threshold groups and raw roots are preserved.

That clustering convention is a transparent reconstruction because the USGS report gives the radius and minimum population but not the PDEPTH clustering implementation. The scan is not a PDEPTH replica, does not produce the report's sheet dip, and does not perform reduced-to-pole or pseudogravity HG. It does not create digitized cross-section truth or recover a geological source. The source report warns of high noise, steep gradients, shallow ambiguous interpretations, possible oblique/finite strike, and depth errors; its interpreted results are a comparator, not hidden ground truth.

The archive also reports normally and reversely magnetized units. An induced-only susceptibility inversion would require magnetization aligned to the inducing field and is not an adequate default for this source. No per-reading uncertainty model is supplied. The survey is therefore not admitted as a validation target for induced-only M04 inversion.

## Browser 1D analytic-signal diagnostic

The profile workbench now computes a source-bound one-dimensional analytic-signal amplitude from the provider-defined `Diurnal_nT` anomaly for the 23 A–W report traverses. Connectors remain browsable but are not silently treated as interpreted traverses. The user chooses a continuation height and peak window and explicitly starts the calculation in a cancellable browser worker. Each output records the settings captured at run time; changing the controls does not silently change an existing result. The operation is local to the browser and leaves all source arrays unchanged.

Let (T(s)) be the measured anomaly along cumulative projected path distance (s), in metres. For each contiguous run of finite provider samples, the method linearly resamples at the run's mean spacing (Delta s=(s_{N-1}-s_0)/(N-1)). It fits and removes a least-squares linear trend, applies a 5-percent cosine taper, and zero-pads to the next power of two at least twice the run length. For Fourier wavenumber (k) and user-selected upward continuation (h), the potential-field transfer is (e^{-|k|h}). The Fourier derivatives are (ik,hat T(k)e^{-|k|h}) horizontally and (-|k|,hat T(k)e^{-|k|h}) vertically. The fitted horizontal slope is restored after inverse transformation. The displayed analytic-signal amplitude is

\[
A(s)=\sqrt{\left(\frac{\partial T}{\partial s}\right)^2+
             \left(\frac{\partial T}{\partial z}\right)^2},
\]

in nT/m. This uses the potential-field relation between horizontal and vertical derivatives for a 2D profile model. The report's default continuation is 200 ft (60.96 m); the browser exposes 0–200 ft and an odd local peak window of 3–51 resampled points, default 31. Each detected peak reports its path distance, amplitude and local three-point curvature (nT/m³). It does not convert peak width to a depth or classify a peak as a confirmed geological contact.

The finite measured path does not provide periodic boundary conditions. The cosine taper reduces the FFT seam, and the larger of the first/last 5-percent taper, three-continuation-height, and half-peak-window margins is blanked from analysis. A provider missing sample splits the input into independent segments; no interpolation is made across it. Acquisition-order cumulative distance is nondecreasing because distinct observations can share projected coordinates. Every row in an adjacent duplicate-position group is unsupported; analysis resumes only in a subsequent strictly increasing segment. Decreasing coordinates are refused. Segment spacing is computed independently and the summary reports the interval averaged over analyzed segment intervals. The resulting amplitude is a method diagnostic, not an exact PDEPTH reproduction: the published report does not provide the executable PDEPTH version, complete numerical settings for every output, or machine-readable interpreted picks for independent parity. This implementation also does not perform PDEPTH's reduced-to-pole or pseudogravity filtering, MSW deconvolution, contact/sheet depth estimation, or 2.5D forward modeling. High source noise, remanence, profile sparsity and nonuniqueness remain material limits.

## Browser local multiple-source Werner contact candidates

The profile workbench also exposes a separate browser-local contact-root scan. It uses the Hansen–Simmonds analytic-signal multiple-source Werner equation, but only for the two-dimensional contact formulation. In each window, the complex least-squares system is solved with NumPy's `lstsq`; the fitted monic polynomial is solved for complex roots. Coordinates are centered and scaled before fitting, then roots are mapped back to measured path distance and positive-down depth. The kernel reports the equation residual and design condition number for every accepted window and counts rank-deficient, ill-conditioned, high-residual, nonfinite, and above-surface rejected windows.

The UI builds the complex signal as (A=\partial T/\partial z+i\,\partial T/\partial s), with (z) positive down. The Fourier profile diagnostic stores its vertical derivative using the conventional positive-up (-|k|) multiplier, so the worker reverses that component before applying the Werner equation. Each selected window uses 22 samples at a caller-selected stride and advances by that stride. This exposes an explicit scale control; it does not claim PDEPTH's exact moving-window indexing. Candidate roots are shown as individual points in distance-versus-depth section coordinates and exported with both source-profile hashes and the run settings.

Before the worker starts, the workbench counts the exact number of windows implied by the selected stride and supported intervals. The browser lane is capped at 10,000 windows; when the selected setting would exceed that bound, the UI shows the projected count and disables Run. Select a wider stride to proceed. This guard prevents predictable resource-limit failures after the runtime has started downloading.

This scan deliberately returns unclustered contact candidates. The Frenchman report's highlighted MSW results targeted magnetic sheets with a 175-point moving window, three solutions, 15-percent-of-depth clustering radius and a minimum cluster size of five. That sheet target and published clustering stage are not implemented here, so this browser view is not the report's MSW result and its points are not geological picks. It provides no field-validation claim: Frenchman Flat reports high magnetic noise, remanence, and many ambiguous shallow solutions. Do not interpret a positive-down root as a recovered source without model-based tests, source-specific assumptions, independent geology and a falsifying validation set.

El panel ofrece además un barrido local de raíces de contacto Werner multifuente en el navegador. Usa la formulación de señal analítica de Hansen–Simmonds para contactos bidimensionales. En cada ventana resuelve un sistema complejo de mínimos cuadrados con `numpy.linalg.lstsq` y obtiene las raíces de un polinomio complejo; centra y escala las coordenadas antes del ajuste, y luego expresa las raíces en distancia medida y profundidad positiva hacia abajo. Informa residuo de ecuación y número de condición de las ventanas aceptadas, además de contar ventanas rechazadas por rango deficiente, mal condicionamiento, residuo alto, valores no finitos o raíces sobre la superficie.

La señal compleja se construye como (A=\partial T/\partial z+i\,\partial T/\partial s), con (z) positivo hacia abajo. Como el diagnóstico Fourier guarda la derivada vertical con el multiplicador positivo-arriba (-|k|), el proceso local invierte ese componente antes de resolver Werner. Cada ventana usa 22 muestras separadas por el salto seleccionado y avanza ese mismo número de filas. Los resultados son candidatos de contacto individuales, sin agrupar; no reproducen la interpretación de láminas, los índices exactos de ventana ni la agrupación publicada por PDEPTH. El informe Frenchman Flat configuró sus soluciones de lámina con ventana móvil de 175 puntos, tres soluciones, radio de agrupación del 15 % de la profundidad y cinco soluciones mínimas por grupo. Esos pasos aún no están implementados. Las raíces no constituyen interpretaciones geológicas ni recuperación de fuentes; el ruido, la remanencia y las soluciones someras ambiguas reportadas para el sitio impiden tratarlas como verdad de campo.

Antes de iniciar el worker, el panel cuenta las ventanas exactas que producirán el salto elegido y los intervalos válidos. La vía del navegador admite hasta 10.000 ventanas; si el ajuste supera ese límite, la interfaz muestra el conteo previsto y desactiva la ejecución. Seleccione un salto mayor para continuar. Así se evita iniciar una descarga del entorno que terminaría en un rechazo de recursos previsible.

On the measured traverse A, the 200 ft continuation browser run (three candidate contacts, stride/advance 16) attempted 1,964 windows. It accepted 1,284 and rejected 680 above-surface roots, returning 3,852 positive-down roots. The maximum accepted equation residual was 0.01338195 and the maximum accepted design condition number was 34,076,920. The large number of unclustered candidates and that conditioning are evidence of ambiguity, not a set of depth picks. The Pyodide 0.29.5/NumPy WebAssembly runtime is downloaded from jsDelivr as needed; the profile remains in the browser, but a first run requires a network connection and can take minutes on a slow link. A cancel control terminates the worker.

En el perfil medido A, la ejecución de navegador con continuación de 200 ft (tres contactos candidatos, salto/avance 16) intentó 1.964 ventanas. Aceptó 1.284 y rechazó 680 raíces sobre la superficie, devolviendo 3.852 raíces de profundidad positiva. El residuo máximo de ecuación aceptado fue 0,01338195 y el número de condición máximo aceptado fue 34.076.920. La gran cantidad de candidatos sin agrupar y ese condicionamiento muestran ambigüedad; no son estimaciones de profundidad. El entorno WebAssembly Pyodide 0.29.5/NumPy se descarga desde jsDelivr cuando hace falta; el perfil permanece en el navegador, pero la primera ejecución requiere red y puede tardar minutos con una conexión lenta. El botón de cancelación termina el worker.

## Reproduction

Set `GEOPHYSICS_LOCAL_DATA_ROOT` to a device-local absolute path outside the repository, or pass `--data-root` explicitly. The pinned source must first be acquired through the source ledger. Then run:

```powershell
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_frenchman_flat.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_frenchman_profiles.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT
```

The second command refuses to overwrite an existing output directory. It validates the normalized table hash and exact row totals before writing the profile bundle. The copied browser assets are pinned by `frontend/src/data/frenchman-flat-profile-index.json`; the Vite data-copy hook verifies the manifest, overview, every compressed profile, byte totals, and source identity. Tests cover full row retention in the builder, exact profile parsing, asterisk missing values, coordinate distance, a quadratic derivative on irregular spacing, duplicate positions, and missing-stencil refusal.

### Reproduce the browser MSW scan locally

Download the workbench's **derived signal and derivatives CSV**, then run from the repository root:

```powershell
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_profile_msw_cli.py `
  .\frenchman-profile-A-analytic-signal.csv `
  .\frenchman-profile-A-msw-candidates.csv `
  --source-count 3 --stride 16
```

The CLI validates the app export schema and source hashes, preserves gaps and repeated stations, enforces input and window limits, uses the same 22-sample windows and stride advance as the browser, and writes all unclustered roots atomically. It refuses to replace an existing output unless `--force` is supplied. This CLI consumes the Frenchman app export; it does not claim to ingest arbitrary third-party profile formats or reproduce PDEPTH's sheet/clustering workflow.

### Reproducir localmente el barrido MSW del navegador

Descargue el **CSV derivado de señal y derivadas** del panel y ejecute desde la raíz del repositorio:

```powershell
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_profile_msw_cli.py `
  .\frenchman-profile-A-analytic-signal.csv `
  .\frenchman-profile-A-msw-candidates.csv `
  --source-count 3 --stride 16
```

La CLI valida el esquema y los hashes fuente, conserva vacíos y estaciones repetidas, aplica límites de entrada/ventanas, y usa las mismas ventanas de 22 muestras y avance que el navegador. Escribe todas las raíces sin agrupar de forma atómica. No reemplaza un archivo existente salvo que se indique `--force`. Esta CLI consume la exportación del caso Frenchman; no afirma leer formatos arbitrarios de perfiles ni reproducir el flujo de láminas/agrupamiento de PDEPTH.

### Independent synthetic numerical cross-check / Comparación numérica sintética independiente

The optional validation lane compares the polynomial-root solver with a bounded nonlinear fit of physical pole coordinates using variable projection for the linear complex residues. Install its isolated CPU dependency and run the deterministic 18-case receipt generator from the repository root:

```powershell
./.venv-pipeline/Scripts/python.exe -m pip install -r data-pipeline/requirements-m03-validation.txt
$env:CAOS_TEMP_ROOT = "D:\_Temp\CAOS_Geophysics"
./.venv-pipeline/Scripts/python.exe tools/m03/msw_direct_comparison.py `
  "$env:CAOS_TEMP_ROOT\msw-direct-comparison.json"
```

The study covers one, two and three ideal contacts, one clean case and five independently seeded 2% complex-RMS noise realizations per source count. It retains all 12 nonlinear starts per run and compares both methods with the synthetic source coordinates. Since the exact forward model generates these signals and both methods fit that same model, this is an inverse-crime-limited numerical comparison; it is not an accuracy or superiority result for field data. The method rationale, equations and run evidence are in `msw-method-research.md` and the M03 validation receipt.

La vía opcional de validación compara el solucionador de raíces polinómicas con un ajuste no lineal acotado de las coordenadas físicas de los polos. La proyección variable elimina los residuos complejos lineales en cada iteración. Instale la dependencia CPU aislada y ejecute el generador determinista de 18 casos desde la raíz del repositorio:

```powershell
./.venv-pipeline/Scripts/python.exe -m pip install -r data-pipeline/requirements-m03-validation.txt
$env:CAOS_TEMP_ROOT = "D:\_Temp\CAOS_Geophysics"
./.venv-pipeline/Scripts/python.exe tools/m03/msw_direct_comparison.py `
  "$env:CAOS_TEMP_ROOT\msw-direct-comparison.json"
```

El estudio cubre uno, dos y tres contactos ideales: un caso limpio y cinco realizaciones independientes de ruido complejo RMS del 2% para cada cantidad de fuentes. Conserva los 12 arranques no lineales de cada ejecución y compara ambos métodos con las coordenadas sintéticas. Como las señales se generan y ajustan con el mismo modelo directo ideal, la comparación tiene la limitación de un crimen inverso; no demuestra exactitud ni superioridad con datos de campo. La justificación, las ecuaciones y la evidencia están en `msw-method-research.md` y en el recibo de validación M03.

## References

1. Phillips, J. D., Burton, B. L., Curry-Elrod, E., and Drellack, S. (2014). *A ground-based magnetic survey of Frenchman Flat, Nevada National Security Site and Nevada Test and Training Range, Nevada: Data release and preliminary interpretation*. USGS Open-File Report 2014-1187. [https://doi.org/10.3133/ofr20141187](https://doi.org/10.3133/ofr20141187).
2. Nabighian, M. N. (1972). The analytic signal of two-dimensional magnetic bodies with polygonal cross-section: its properties and use for automated anomaly interpretation. *Geophysics*, 37(3), 507-517. [https://doi.org/10.1190/1.1440276](https://doi.org/10.1190/1.1440276).
3. Hansen, R. O., and Simmonds, M. (1993). Multiple-source Werner deconvolution. *Geophysics*, 58(12), 1792-1800. [https://doi.org/10.1190/1.1443394](https://doi.org/10.1190/1.1443394).
4. Phillips, J. D. (2018). *PDEPTH: A computer program for the geophysical interpretation of magnetic and gravity profiles through Fourier filtering, source-depth analysis, and forward modeling*. USGS Techniques and Methods 7-C17. [https://doi.org/10.3133/tm7C17](https://doi.org/10.3133/tm7C17).
