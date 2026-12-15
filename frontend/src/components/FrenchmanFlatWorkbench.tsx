import { memo, useEffect, useMemo, useState } from "react";
import { Cite, Refs } from "@fasl-work/caos-app-shell";
import { appBase } from "../science";
import artifactIndex from "../data/frenchman-flat-profile-index.json";
import { Plot } from "./ScientificPlots";
import {
  cumulativeFrenchmanDistance, nonuniformProfileDerivative,
  parseFrenchmanProfileCsv, verifyFrenchmanProfilePayload, type FrenchmanObservation, type FrenchmanOverview,
  type FrenchmanProfileManifest,
} from "../api/magnetic-frenchman-flat";
import type { AnalyticSignalProfile } from "../api/magnetic-profile-methods";

const MANIFEST_PATH = "field/frenchman-flat/manifest.json";
const OVERVIEW_PATH = "field/frenchman-flat/overview.json";
const MAIN_LINES = new Set("A B C D E F G H I J K L M N O P Q R S T U V W".split(" "));
type WernerCandidate = { distance_m: number; depth_m: number; residue_real: number; residue_imag: number };
type WernerCluster = { candidate_count: number; distance_m: number; depth_m: number; distance_spread_m: number; depth_spread_m: number; retained_by_minimum: boolean };
type WernerWindowSummary = {
  attemptedWindows: number; acceptedWindows: number; rejectedReasons: Record<string, number>;
  medianRelativeL2Residual: number | null; maximumRelativeL2Residual: number | null;
  medianForwardRelativeL2Residual: number | null; maximumForwardRelativeL2Residual: number | null;
  maximumDesignConditionNumber: number | null; candidates: WernerCandidate[]; clusters: WernerCluster[];
};
type WernerSegment = { distanceM: number[]; horizontal: number[]; vertical: number[] };
const WERNER_WINDOW_LIMIT = 10_000;
type Channel = "Diurnal_nT" | "Mag_nT" | "BaseMag_nT" | "closure";
const CHANNELS: Record<Channel, [string, string, string]> = {
  Diurnal_nT: ["Diurnal_nT · source channel", "Diurnal_nT · canal fuente", "nT"],
  Mag_nT: ["Observed total field", "Campo total observado", "nT"],
  BaseMag_nT: ["Base-station total field", "Campo total de estación base", "nT"],
  closure: ["Observed − base − reported diurnal", "Observado − base − diurno informado", "nT"],
};

async function fetchPinnedJson<T>(path: string, maxBytes: number, expectedBytes: number, expectedSha: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(`${appBase}data/${path}`, { signal, cache: "no-cache" });
  if (!response.ok) throw new Error(`HTTP ${response.status} while loading ${path}`);
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (bytes.byteLength !== expectedBytes || bytes.byteLength > maxBytes || await sha256(bytes) !== expectedSha) throw new Error(`${path} differs from its source-bound size or SHA-256.`);
  return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)) as T;
}

function sha256(bytes: Uint8Array): Promise<string> {
  const stableBytes = new Uint8Array(bytes.byteLength);
  stableBytes.set(bytes);
  return crypto.subtle.digest("SHA-256", stableBytes.buffer).then(hash =>
    [...new Uint8Array(hash)].map(value => value.toString(16).padStart(2, "0")).join(""));
}

function downloadText(name: string, text: string, mediaType: string) {
  const url = URL.createObjectURL(new Blob([text], { type: mediaType }));
  const anchor = document.createElement("a"); anchor.href = url; anchor.download = name; anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 30_000);
}

function number(value: number | null, es: boolean, digits = 7): string {
  return value === null ? (es ? "sin dato" : "missing") : new Intl.NumberFormat(es ? "es-CL" : "en-US", { maximumSignificantDigits: digits }).format(value);
}

function buildWernerSegments(result: AnalyticSignalProfile | null | undefined): WernerSegment[] {
  if (!result) return [];
  const segments: WernerSegment[] = [];
  let segment: WernerSegment = { distanceM: [], horizontal: [], vertical: [] };
  const flush = () => {
    if (segment.distanceM.length >= 30) segments.push(segment);
    segment = { distanceM: [], horizontal: [], vertical: [] };
  };
  for (let i = 0; i < result.distanceM.length; i++) {
    const horizontal = result.horizontalDerivativeNtPerM[i];
    const vertical = result.verticalDerivativeNtPerM[i];
    if (horizontal === null || vertical === null || !Number.isFinite(horizontal) || !Number.isFinite(vertical) ||
        (segment.distanceM.length && result.distanceM[i] <= segment.distanceM[segment.distanceM.length - 1])) {
      flush();
      continue;
    }
    segment.distanceM.push(result.distanceM[i]);
    segment.horizontal.push(horizontal);
    segment.vertical.push(vertical);
  }
  flush();
  return segments;
}

function countWernerWindows(segments: WernerSegment[], stride: number, windowSamples: number): { windows: number; usableSegments: number } {
  const lastOffset = (windowSamples - 1) * stride;
  const usable = segments.filter(segment => segment.distanceM.length > lastOffset);
  const windows = usable.reduce((sum, segment) =>
    sum + Math.ceil((segment.distanceM.length - lastOffset) / stride), 0);
  return { windows, usableSegments: usable.length };
}

const FrenchmanAnalyticSignal = memo(function FrenchmanAnalyticSignal({ es, rows, distance, manifest, profileRef, lineId, mainLine }: {
  es: boolean; rows: FrenchmanObservation[]; distance: number[]; manifest: FrenchmanProfileManifest | null;
  profileRef: FrenchmanProfileManifest["profiles"][number] | undefined; lineId: string; mainLine: boolean;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [continuationHeightFt, setContinuationHeightFt] = useState(200);
  const [peakWindow, setPeakWindow] = useState(31);
  const [analyticSignal, setAnalyticSignal] = useState<{ result: AnalyticSignalProfile | null; error: string; working: boolean } | null>(null);
  const [runSettings, setRunSettings] = useState<{ heightFt: number; peakWindow: number } | null>(null);
  const [wernerSourceCount, setWernerSourceCount] = useState(3);
  const [wernerStride, setWernerStride] = useState(1);
  const [wernerWindowSamples, setWernerWindowSamples] = useState(175);
  const [wernerRun, setWernerRun] = useState<{ sourceCount: number; stride: number; windowSamples: number } | null>(null);
  const [wernerResult, setWernerResult] = useState<{ results: WernerWindowSummary[]; error: string; stage: string; skippedShortSegments: number } | null>(null);
  const wernerSegments = useMemo(() => buildWernerSegments(analyticSignal?.result), [analyticSignal?.result]);
  const wernerPreview = countWernerWindows(wernerSegments, wernerStride, wernerWindowSamples);

  useEffect(() => {
    if (!rows.length || !mainLine || !runSettings) return;
    setAnalyticSignal({ result: null, error: "", working: true });
    const worker = new Worker(new URL("../workers/frenchman-profile-methods.worker.ts", import.meta.url), { type: "module" });
    worker.onmessage = (event: MessageEvent<{ result?: AnalyticSignalProfile; error?: string }>) => {
      setAnalyticSignal(event.data.error
        ? { result: null, error: event.data.error, working: false }
        : { result: event.data.result ?? null, error: "", working: false });
      worker.terminate();
    };
    worker.onerror = event => {
      setAnalyticSignal({ result: null, error: event.message || "The profile worker failed.", working: false });
      worker.terminate();
    };
    worker.postMessage({ distanceM: distance, valuesNt: rows.map(row => row.Diurnal_nT),
      continuationHeightM: runSettings.heightFt * 0.3048, peakWindowSamples: runSettings.peakWindow });
    return () => worker.terminate();
  }, [rows, distance, mainLine, runSettings]);

  useEffect(() => {
    if (!analyticSignal?.result || !wernerRun) return;
    const segments = wernerSegments;
    if (!segments.length) {
      setWernerResult({ results: [], error: t("No supported contiguous interval is long enough for the selected solver window.", "Ningún intervalo continuo válido alcanza la ventana del método."), stage: "", skippedShortSegments: 0 });
      return;
    }
    const windowCount = countWernerWindows(segments, wernerRun.stride, wernerRun.windowSamples).windows;
    if (windowCount > WERNER_WINDOW_LIMIT) {
      setWernerResult({ results: [], error: t(
        `This stride creates ${windowCount.toLocaleString()} windows; the browser limit is ${WERNER_WINDOW_LIMIT.toLocaleString()}. Increase the stride before running.`,
        `Este salto crea ${windowCount.toLocaleString()} ventanas; el límite del navegador es ${WERNER_WINDOW_LIMIT.toLocaleString()}. Aumente el salto antes de ejecutar.`,
      ), stage: "", skippedShortSegments: 0 });
      return;
    }
    setWernerResult({ results: [], error: "", stage: t("Starting local Python runtime…", "Iniciando Python local…"), skippedShortSegments: 0 });
    const worker = new Worker(new URL("../workers/frenchman-msw.worker.ts", import.meta.url), { type: "module" });
    worker.onmessage = (event: MessageEvent<{ stage?: string; result?: WernerWindowSummary[]; skippedShortSegments?: number; error?: string }>) => {
      if (event.data.stage) setWernerResult(current => current ? { ...current, stage: event.data.stage === "loading-python-numpy"
        ? t("Loading the local Python and NumPy runtime from jsDelivr…", "Cargando el entorno local de Python y NumPy desde jsDelivr…")
        : t("Solving overlapping windows locally in this browser…", "Resolviendo ventanas superpuestas localmente en este navegador…") } : current);
      if (event.data.result) setWernerResult({ results: event.data.result, error: "", stage: "", skippedShortSegments: event.data.skippedShortSegments ?? 0 });
      if (event.data.error) setWernerResult({ results: [], error: event.data.error, stage: "", skippedShortSegments: 0 });
      if (event.data.result || event.data.error) worker.terminate();
    };
    worker.onerror = event => {
      setWernerResult({ results: [], error: event.message || t("The local Werner worker failed.", "Falló el proceso local Werner."), stage: "", skippedShortSegments: 0 });
      worker.terminate();
    };
    worker.postMessage({ segments, sourceCount: wernerRun.sourceCount, sampleStride: wernerRun.stride, windowSamples: wernerRun.windowSamples });
    return () => worker.terminate();
  }, [analyticSignal?.result, wernerRun, wernerSegments]);

  const duplicateRows = distance.filter((value, index) =>
    (index > 0 && value === distance[index - 1]) || (index + 1 < distance.length && value === distance[index + 1])).length;
  const download = () => {
    if (!manifest || !profileRef || !analyticSignal?.result) return;
    const result = analyticSignal.result;
    const lines = [
      `# schema: inverse-earth.frenchman-flat-1d-analytic-signal/v3`,
      `# source_id: ${manifest.source_id}`,
      `# source_sha256: ${manifest.source_sha256}`,
      `# source_profile_line_id: ${profileRef.line_id}`,
      `# source_profile_gzip_sha256: ${profileRef.sha256}`,
      `# source_profile_decoded_sha256: ${profileRef.uncompressed_sha256}`,
      `# duplicate_station_rows_excluded: ${duplicateRows}`,
      `# source_channel: Diurnal_nT (provider-defined observed minus base anomaly)`,
      `# continuation_height_m: ${(runSettings!.heightFt * 0.3048).toPrecision(12)}`,
      `# continuation_transfer: exp(-abs(k)*height)`,
      `# resampling: linear at mean cumulative-path spacing; source rows are not modified`,
      `# detrend: least-squares linear trend removed before transform and its horizontal slope restored`,
      `# edge_taper: 5% cosine; unsupported edge samples are blank; never bridge missing or duplicate source rows`,
      `# peak_window_samples: ${runSettings!.peakWindow}`,
      `# mean_analyzed_resampling_interval_m: ${result.sampleSpacingM.toPrecision(12)}`,
      `# edge_excluded_samples_per_valid_segment: ${result.edgeExcludedSamples}`,
      `# source_shape_fit: local least-squares fits to ideal 2D contact and thin-sheet analytic-signal amplitude shapes; grid search eliminates linear scale and offset`,
      `# separation_search: per valid segment, h_min=max(0.2*spacing,1e-6 m); h_max=max(1.01*h_min,3*half_window*spacing); 3 bounded 9x9 refinements`,
      `# fitted_parameter: absolute vertical separation from the upward-continued observation plane; the analytic-signal amplitude cannot identify above versus below`,
      `# fit_limits: ideal isolated 2D geometry; no uncertainty interval; a separation-bound or blank fit is unresolved; fit quality does not validate geological truth`,
      `# interpretation: profile diagnostic and ideal-shape model fits only; not PDEPTH parity or accepted contact picks`,
      "distance_m,analytic_signal_amplitude_nT_per_m,horizontal_derivative_nT_per_m,vertical_derivative_nT_per_m,is_local_peak,contact_center_m,contact_absolute_vertical_separation_from_continued_plane_m,contact_normalized_rmse,contact_r_squared,contact_separation_boundary_limited,contact_center_boundary_limited,sheet_center_m,sheet_absolute_vertical_separation_from_continued_plane_m,sheet_normalized_rmse,sheet_r_squared,sheet_separation_boundary_limited,sheet_center_boundary_limited",
    ];
    const peaksBySample = new Map(result.peaks.map(peak => [peak.sampleIndex, peak]));
    for (let i = 0; i < result.distanceM.length; i++) {
      const peak = peaksBySample.get(i);
      const contact = peak?.contactFit, sheet = peak?.sheetFit;
      lines.push([result.distanceM[i], result.amplitudeNtPerM[i] ?? "", result.horizontalDerivativeNtPerM[i] ?? "",
        result.verticalDerivativeNtPerM[i] ?? "", peak ? 1 : 0, contact?.fittedCenterM ?? "",
        contact?.absoluteVerticalSeparationM ?? "", contact?.normalizedRmse ?? "", contact?.rSquared ?? "",
        contact?.separationBoundaryLimited ?? "", contact?.centerBoundaryLimited ?? "", sheet?.fittedCenterM ?? "",
        sheet?.absoluteVerticalSeparationM ?? "", sheet?.normalizedRmse ?? "", sheet?.rSquared ?? "",
        sheet?.separationBoundaryLimited ?? "", sheet?.centerBoundaryLimited ?? ""].join(","));
    }
    downloadText(`USGS-Frenchman-Flat-${lineId}-1d-analytic-signal.csv`, lines.join("\n") + "\n", "text/csv;charset=utf-8");
  };

  const wernerCandidates = wernerResult?.results.flatMap(result => result.candidates)
    .sort((left, right) => left.distance_m - right.distance_m || left.depth_m - right.depth_m) ?? [];
  const wernerClusters = wernerResult?.results.flatMap(result => result.clusters)
    .sort((left, right) => left.distance_m - right.distance_m || left.depth_m - right.depth_m) ?? [];
  const downloadWerner = () => {
    if (!manifest || !profileRef || !wernerResult || !runSettings || !wernerRun) return;
    const lines = [
      "# schema: inverse-earth.frenchman-flat-msw-contact-candidates/v1",
      `# source_sha256: ${manifest.source_sha256}`,
      `# source_profile_line_id: ${profileRef.line_id}`,
      `# source_profile_gzip_sha256: ${profileRef.sha256}`,
      `# source_profile_decoded_sha256: ${profileRef.uncompressed_sha256}`,
      `# source_channel: Diurnal_nT (provider-defined observed minus base anomaly)`,
      `# continuation_height_m: ${(runSettings.heightFt * 0.3048).toPrecision(12)}`,
      `# algorithm: Hansen-Simmonds multiple-source Werner contacts; independent implementation, not PDEPTH parity`,
      "# execution: client-side Pyodide 0.29.5 and NumPy in a Web Worker; profile samples are not uploaded",
      "# acceptance_max_linear_equation_relative_l2_residual: 0.25",
      "# acceptance_max_design_condition_number: 1e10",
      `# maximum_accepted_profile_forward_relative_l2_residual: ${Math.max(...wernerResult.results.map(item => item.maximumForwardRelativeL2Residual ?? 0))}`,
      `# source_count_per_window: ${wernerRun.sourceCount}`,
      `# selected_observations_per_window: ${wernerRun.windowSamples}`,
      `# sample_stride_and_window_advance: ${wernerRun.stride}`,
      "# candidate_roots_are_unclustered: true",
      "distance_m,depth_positive_down_m,residue_real,residue_imag",
    ];
    for (const candidate of wernerCandidates) lines.push([candidate.distance_m, candidate.depth_m, candidate.residue_real, candidate.residue_imag].join(","));
    downloadText(`USGS-Frenchman-Flat-${lineId}-msw-candidates.csv`, lines.join("\n") + "\n", "text/csv;charset=utf-8");
  };
  const downloadWernerClusters = () => {
    if (!manifest || !profileRef || !wernerResult || !runSettings || !wernerRun) return;
    const lines = [
      "# schema: inverse-earth.frenchman-flat-msw-clusters/v1",
      `# source_sha256: ${manifest.source_sha256}`,
      `# source_profile_line_id: ${profileRef.line_id}`,
      `# source_profile_gzip_sha256: ${profileRef.sha256}`,
      `# source_profile_decoded_sha256: ${profileRef.uncompressed_sha256}`,
      "# repeated-window roots are grouped by connected components in x-depth Euclidean distance <= 0.15 * min(depth_i, depth_j)",
      "# this explicit deterministic rule and arithmetic-centroid summary are not PDEPTH output parity or geological picks",
      "# minimum_population: 5; all clusters are retained in this export with a retained_by_minimum flag",
      "distance_centroid_m,depth_centroid_positive_down_m,candidate_count,distance_range_m,depth_range_m,retained_by_minimum",
    ];
    for (const cluster of wernerClusters) lines.push([cluster.distance_m, cluster.depth_m, cluster.candidate_count,
      cluster.distance_spread_m, cluster.depth_spread_m, cluster.retained_by_minimum].join(","));
    downloadText(`USGS-Frenchman-Flat-${lineId}-msw-clusters.csv`, lines.join("\n") + "\n", "text/csv;charset=utf-8");
  };

  return <section className="project-note" data-testid="frenchman-profile-analytic-signal">
    <h2>{t("1D profile analytic-signal amplitude", "Amplitud de señal analítica del perfil 1D")}</h2>
    <p>{t("This client-side method resamples at mean path spacing, removes/restores a fitted linear trend, applies a 5% cosine edge taper and Fourier continuation exp(−|k|h), then computes A(s)=√[(∂T/∂s)²+(∂T/∂z)²] from the source-defined Diurnal_nT channel. A local window fits two competing ideal 2D shapes: contact A∝[h²+(s−c)²]⁻¹ᐟ² and thin sheet A∝[h²+(s−c)²]⁻¹. Here h=|z_source−z_plane|: amplitude depends on h² and cannot determine which side of the continued plane contains a source. It is not a depth below ground or a geological pick. Scale and local offset are eliminated by least squares over a bounded separation/center grid; normalized residual and R² report fit only, not uncertainty or accuracy. A separation at its search bound is blank; a center-bound fit is flagged. Duplicate positions are excluded; missing rows are never bridged. The export and table retain unresolved results.", "Este método local remuestrea al espaciamiento medio, quita/restaura una tendencia lineal ajustada, aplica una ventana cosenoidal del 5 % y continuación Fourier exp(−|k|h), y calcula A(s)=√[(∂T/∂s)²+(∂T/∂z)²] desde el canal fuente Diurnal_nT. Una ventana local ajusta dos formas 2D ideales en competencia: contacto A∝[h²+(s−c)²]⁻¹ᐟ² y lámina delgada A∝[h²+(s−c)²]⁻¹. Aquí h=|z_fuente−z_plano|: la amplitud depende de h² y no determina de qué lado del plano continuado está la fuente. No es profundidad bajo terreno ni un contacto geológico. Escala y offset local se eliminan por mínimos cuadrados sobre una grilla acotada de separación/centro; residuo normalizado y R² describen el ajuste, no incertidumbre ni exactitud. Una separación en su límite de búsqueda queda vacía; un centro limitado se marca por separado. Se excluyen posiciones duplicadas; nunca se unen filas faltantes. La tabla y exportación conservan resultados no resueltos.")}
      <Cite id="nabh1972analytic" paren/> <Cite id="usgsanalytic2002" paren/> <Cite id="phillips2000sources" paren/></p>
    <Refs ids={["nabh1972analytic", "usgsanalytic2002", "phillips2000sources"]} label={t("Source references", "Referencias fuente")}/>
    {mainLine ? <>
      <div className="processing-controls">
        <label className="select-control"><span>{t("Fourier upward-continuation height", "Altura de continuación ascendente Fourier")} · {continuationHeightFt} ft / {(continuationHeightFt * 0.3048).toFixed(1)} m</span><input type="range" min="0" max="200" step="5" value={continuationHeightFt} onChange={event => setContinuationHeightFt(Number(event.target.value))}/></label>
        <label className="select-control"><span>{t("Local peak window", "Ventana de máximos locales")} · {peakWindow} {t("uniform samples", "muestras uniformes")}</span><input type="range" min="3" max="51" step="2" value={peakWindow} onChange={event => setPeakWindow(Number(event.target.value))}/></label>
        <button className="btn" type="button" disabled={analyticSignal?.working || !rows.length} onClick={() => setRunSettings({ heightFt: continuationHeightFt, peakWindow })}>{t("Run analytic signal with selected settings", "Calcular señal analítica con estos parámetros")}</button>
        <button className="btn" type="button" disabled={!analyticSignal?.result || analyticSignal.working || !runSettings} onClick={download}>{t("Download derived signal and derivatives CSV", "Descargar CSV de señal y derivadas")}</button>
      </div>
      {analyticSignal?.working && <p role="status">{t("Computing the complete traverse in a background browser worker…", "Calculando el perfil completo en un proceso en segundo plano del navegador…")}</p>}
      {analyticSignal?.error && <p role="alert">{analyticSignal.error}</p>}
      {analyticSignal?.result && runSettings && <p className="processing-summary">{t("Displayed result calculated with", "Resultado mostrado calculado con")} {runSettings.heightFt} ft / {runSettings.peakWindow} {t("samples", "muestras")}{continuationHeightFt !== runSettings.heightFt || peakWindow !== runSettings.peakWindow ? ` · ${t("Selected controls differ; run again to apply them.", "Los controles seleccionados difieren; vuelva a calcular para aplicarlos.")}` : ""}</p>}
      {analyticSignal?.result && <>
        <Plot x={analyticSignal.result.distanceM} series={[{ name: t("Analytic-signal amplitude", "Amplitud de señal analítica"), values: analyticSignal.result.amplitudeNtPerM.map(value => value ?? Number.NaN) }]} title={`${lineId} · ${t("1D analytic-signal diagnostic", "diagnóstico de señal analítica 1D")}`} xLabel={t("Uniform distance along measured path [m]", "Distancia uniforme en trayectoria medida [m]")} yLabel="nT/m"/>
        <div className="processing-summary"><span>{t("Mean analyzed resampling interval", "Intervalo medio de remuestreo analizado")} {number(analyticSignal.result.sampleSpacingM, es)} m</span><span>{t("Duplicate-position rows excluded", "Filas excluidas por posición duplicada")} {duplicateRows}</span><span>{t("Edge-excluded samples per valid segment", "Muestras excluidas en cada borde de segmento válido")} {analyticSignal.result.edgeExcludedSamples}</span><span>{t("Detected local maxima", "Máximos locales detectados")} ({runSettings?.peakWindow}-point) {analyticSignal.result.peaks.length}</span><span>{t("Original missing source values", "Valores fuente originalmente faltantes")} {rows.filter(row => row.Diurnal_nT === null).length}</span></div>
        <div className="processing-summary"><span>{t("Contact-shape separation resolved / peaks", "Separación resuelta modelo contacto / máximos")} {analyticSignal.result.peaks.filter(peak => peak.contactFit.absoluteVerticalSeparationM !== null).length} / {analyticSignal.result.peaks.length}</span><span>{t("Contact-shape separation-bound fits", "Ajustes contacto en límite de separación")} {analyticSignal.result.peaks.filter(peak => peak.contactFit.separationBoundaryLimited).length}</span><span>{t("Sheet-shape separation resolved / peaks", "Separación resuelta modelo lámina / máximos")} {analyticSignal.result.peaks.filter(peak => peak.sheetFit.absoluteVerticalSeparationM !== null).length} / {analyticSignal.result.peaks.length}</span><span>{t("Sheet-shape separation-bound fits", "Ajustes lámina en límite de separación")} {analyticSignal.result.peaks.filter(peak => peak.sheetFit.separationBoundaryLimited).length}</span></div>
        {analyticSignal.result.peaks.length > 0 && <div className="table-wrap"><table><thead><tr><th>{t("Peak path distance [m]", "Distancia del máximo [m]")}</th><th>{t("Amplitude [nT/m]", "Amplitud [nT/m]")}</th><th>{t("Contact fit: plane separation / R² [m]", "Ajuste contacto: separación al plano / R² [m]")}</th><th>{t("Thin-sheet fit: plane separation / R² [m]", "Ajuste lámina: separación al plano / R² [m]")}</th><th>{t("Fit boundary", "Límite del ajuste")}</th></tr></thead><tbody>{[...analyticSignal.result.peaks].sort((a,b) => b.amplitudeNtPerM - a.amplitudeNtPerM).slice(0, 12).map((peak,index) => <tr key={`${peak.sampleIndex}-${index}`}><td>{number(peak.distanceM,es,8)}</td><td>{number(peak.amplitudeNtPerM,es,8)}</td><td>{peak.contactFit.absoluteVerticalSeparationM === null ? t("unresolved", "sin resolver") : `${number(peak.contactFit.absoluteVerticalSeparationM,es,2)} / ${number(peak.contactFit.rSquared,es,3)}`}</td><td>{peak.sheetFit.absoluteVerticalSeparationM === null ? t("unresolved", "sin resolver") : `${number(peak.sheetFit.absoluteVerticalSeparationM,es,2)} / ${number(peak.sheetFit.rSquared,es,3)}`}</td><td>{[peak.contactFit.boundaryLimited && t("contact", "contacto"), peak.sheetFit.boundaryLimited && t("sheet", "lámina")].filter(Boolean).join(", ") || t("none", "ninguno")}</td></tr>)}</tbody></table></div>}
        <section className="project-note" data-testid="frenchman-profile-msw">
          <h3>{t("Multiple-source Werner contact candidates", "Candidatos de contacto Werner multifuente")}</h3>
          <p>{t("This browser-local solver applies the Hansen–Simmonds complex least-squares/polynomial-root formulation. Repeated-window roots are also summarized using the USGS report's 15%-of-depth radius and five-solution minimum, with a declared connected-component rule and arithmetic centroids. The report does not document PDEPTH's exact clustering implementation; these summaries are therefore a transparent reconstruction, not PDEPTH parity or geological picks. All roots and below-threshold clusters remain exportable. Inspect conditioning and rejection counts before interpretation. Pyodide 0.29.5 and NumPy load from jsDelivr when needed; computation and profile data stay in this browser.", "Este método local aplica la formulación de mínimos cuadrados complejos y raíces polinomiales de Hansen–Simmonds. Las raíces de ventanas repetidas también se resumen con el radio del 15 % de la profundidad y el mínimo de cinco soluciones del informe USGS, mediante una regla declarada de componentes conexos y centroides aritméticos. El informe no documenta el algoritmo exacto de agrupamiento de PDEPTH; estos resúmenes son una reconstrucción transparente, no paridad con PDEPTH ni picks geológicos. Todas las raíces y los grupos bajo el umbral se pueden exportar. Revise el condicionamiento y los rechazos antes de interpretar. Pyodide 0.29.5 y NumPy se cargan desde jsDelivr; el cálculo y los datos permanecen en este navegador.")}</p>
          <div className="processing-controls">
            <label className="select-control"><span>{t("Contacts solved per window", "Contactos por ventana")}</span><select className="select" value={wernerSourceCount} onChange={event => setWernerSourceCount(Number(event.target.value))}><option value={1}>1</option><option value={2}>2</option><option value={3}>3</option></select></label>
            <label className="select-control"><span>{t("Selected observations per window", "Observaciones seleccionadas por ventana")}</span><select className="select" value={wernerWindowSamples} onChange={event => setWernerWindowSamples(Number(event.target.value))}><option value={22}>22 · {t("compact scan", "barrido compacto")}</option><option value={175}>175 · {t("USGS report parameter", "parámetro del informe USGS")}</option></select></label>
            <label className="select-control"><span>{t("Sample stride / window advance", "Salto de muestras / avance")}</span><select className="select" value={wernerStride} onChange={event => setWernerStride(Number(event.target.value))}><option value={1}>1 · {t("dense", "denso")}</option><option value={2}>2</option><option value={4}>4</option><option value={8}>8 · {t("169-row span", "alcance de 169 filas")}</option><option value={16}>16 · {t("337-row span", "alcance de 337 filas")}</option></select></label>
            {analyticSignal.result && <p className="processing-summary">{t("Planned windows", "Ventanas previstas")} {wernerPreview.windows.toLocaleString()} / {WERNER_WINDOW_LIMIT.toLocaleString()} · {t("supported intervals", "intervalos válidos")} {wernerPreview.usableSegments} · {wernerWindowSamples} {t("observations/window", "observaciones/ventana")}</p>}
            {analyticSignal.result && wernerPreview.windows > WERNER_WINDOW_LIMIT && <p role="alert">{t(
              `This stride exceeds the browser limit by ${ (wernerPreview.windows - WERNER_WINDOW_LIMIT).toLocaleString()} windows. Select a wider stride.`,
              `Este salto supera el límite del navegador por ${(wernerPreview.windows - WERNER_WINDOW_LIMIT).toLocaleString()} ventanas. Seleccione un salto mayor.`,
            )}</p>}
            <button className="btn" type="button" disabled={!analyticSignal.result || !!wernerResult?.stage || !wernerPreview.usableSegments || wernerPreview.windows > WERNER_WINDOW_LIMIT} onClick={() => { setWernerResult(null); setWernerRun({ sourceCount: wernerSourceCount, stride: wernerStride, windowSamples: wernerWindowSamples }); }}>{t("Solve local Werner windows", "Resolver ventanas Werner localmente")}</button>
            {wernerResult?.stage && <button className="btn" type="button" onClick={() => { setWernerRun(null); setWernerResult({ results: [], error: t("Cancelled in this browser; no result was produced.", "Cancelado en este navegador; no se generó un resultado."), stage: "", skippedShortSegments: 0 }); }}>{t("Cancel calculation", "Cancelar cálculo")}</button>}
            <button className="btn" type="button" disabled={!wernerCandidates.length || !!wernerResult?.stage} onClick={downloadWerner}>{t("Export all unclustered roots", "Exportar todas las raíces sin agrupar")}</button>
            <button className="btn" type="button" disabled={!wernerClusters.length || !!wernerResult?.stage} onClick={downloadWernerClusters}>{t("Export cluster summaries", "Exportar resúmenes de grupos")}</button>
          </div>
          {wernerResult?.stage && <p role="status">{wernerResult.stage}</p>}
          {wernerResult?.error && <p role="alert">{wernerResult.error}</p>}
          {wernerResult && !wernerResult.stage && !wernerResult.error && <p role="status">{t("Window scan finished. Roots are candidates only; rejected windows remain counted.", "Barrido terminado. Las raíces son solo candidatas; se mantienen los rechazos contados.")}</p>}
          {wernerResult && !wernerResult.stage && !wernerResult.error && <div className="processing-summary" data-testid="frenchman-msw-summary"><span>{t("Attempted windows", "Ventanas intentadas")} {wernerResult.results.reduce((sum, item) => sum + item.attemptedWindows, 0).toLocaleString()}</span><span>{t("Accepted windows", "Ventanas aceptadas")} {wernerResult.results.reduce((sum, item) => sum + item.acceptedWindows, 0).toLocaleString()}</span><span>{t("Rejected windows", "Ventanas rechazadas")} {wernerResult.results.reduce((sum, item) => sum + Object.values(item.rejectedReasons).reduce((a, b) => a + b, 0), 0).toLocaleString()}</span><span>{t("Short segments skipped", "Segmentos cortos omitidos")} {wernerResult.skippedShortSegments}</span><span>{t("Positive-depth candidate roots", "Raíces candidatas de profundidad positiva")} {wernerCandidates.length.toLocaleString()}</span><span>{t("Clusters meeting five-root minimum", "Grupos que cumplen el mínimo de cinco raíces")} {wernerClusters.filter(cluster => cluster.retained_by_minimum).length.toLocaleString()}</span><span>{t("All clusters, including below-minimum", "Todos los grupos, incluso bajo el mínimo")} {wernerClusters.length.toLocaleString()}</span><span>{t("Maximum accepted linear-equation residual", "Residuo máximo aceptado de ecuación lineal")} {number(Math.max(...wernerResult.results.map(item => item.maximumRelativeL2Residual ?? 0)), es)}</span><span>{t("Maximum accepted forward-data residual", "Residuo máximo aceptado de reconstrucción de datos")} {number(Math.max(...wernerResult.results.map(item => item.maximumForwardRelativeL2Residual ?? 0)), es)}</span><span>{t("Maximum accepted design condition number", "Número de condición máximo aceptado")} {number(Math.max(...wernerResult.results.map(item => item.maximumDesignConditionNumber ?? 0)), es)}</span><span>{t("Rejection reasons", "Motivos de rechazo")} {Object.entries(wernerResult.results.flatMap(item => Object.entries(item.rejectedReasons)).reduce<Record<string, number>>((counts, [reason, count]) => ({ ...counts, [reason]: (counts[reason] ?? 0) + count }), {})).map(([reason, count]) => `${reason}: ${count.toLocaleString()}`).join(" · ") || t("none", "ninguno")}</span></div>}
          {wernerCandidates.length > 0 && <>
            <WernerSection candidates={wernerCandidates} es={es} lineId={lineId}/>
            <WernerClusterSection clusters={wernerClusters} es={es} lineId={lineId}/>
          </>}
        </section>
      </>}
    </> : <p>{t("The USGS report's profile interpretation used the 23 A–W traverse lines. Connectors are retained for data access but are not analyzed here as if they were interpreted traverses.", "La interpretación de perfiles del informe USGS utilizó las 23 líneas A–W. Los conectores se conservan para acceso a datos, pero no se analizan aquí como si fueran perfiles interpretados.")}</p>}
  </section>;
});

function WernerSection({ candidates, es, lineId }: { candidates: WernerCandidate[]; es: boolean; lineId: string }) {
  const width = 960, height = 430, left = 76, right = 24, top = 26, bottom = 62;
  const xMin = Math.min(...candidates.map(point => point.distance_m));
  const xMax = Math.max(...candidates.map(point => point.distance_m));
  const yMax = Math.max(1, ...candidates.map(point => point.depth_m)) * 1.05;
  const plotWidth = width - left - right, plotHeight = height - top - bottom;
  const shown = candidates.length > 6_000
    ? candidates.filter((_, index) => index % Math.ceil(candidates.length / 6_000) === 0)
    : candidates;
  const ticks = Array.from({ length: 5 }, (_, i) => i / 4);
  const fmt = (value: number) => new Intl.NumberFormat(es ? "es-CL" : "en-US", { maximumSignificantDigits: 4 }).format(value);
  return <figure className="science-plot" data-testid="frenchman-msw-section">
    <figcaption><span>{lineId} · {es ? "raíces candidatas de contacto" : "candidate contact roots"} · {es ? "sin agrupar" : "unclustered"}</span><output>m</output></figcaption>
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={es ? "Sección de raíces de contacto con profundidad positiva hacia abajo" : "Contact candidate section with positive depth downward"} preserveAspectRatio="xMidYMid meet" style={{ display: "block", width: "100%", height: "auto", color: "var(--color-fg, currentColor)" }}>
      {ticks.map(tick => <g key={tick}>
        <line x1={left} x2={width - right} y1={top + plotHeight * tick} y2={top + plotHeight * tick} stroke="currentColor" opacity={0.18}/>
        <text x={left - 10} y={top + plotHeight * tick + 4} textAnchor="end" fill="currentColor" fontSize="12">{fmt(yMax * tick)}</text>
        <line x1={left + plotWidth * tick} x2={left + plotWidth * tick} y1={top} y2={top + plotHeight} stroke="currentColor" opacity={0.12}/>
        <text x={left + plotWidth * tick} y={height - 28} textAnchor="middle" fill="currentColor" fontSize="12">{fmt(xMin + (xMax - xMin) * tick)}</text>
      </g>)}
      <line x1={left} x2={width - right} y1={top} y2={top} stroke="currentColor" strokeWidth="2"/>
      <text x={left + plotWidth / 2} y={height - 5} textAnchor="middle" fill="currentColor" fontSize="13">{es ? "Distancia acumulada en trayectoria [m]" : "Cumulative measured-path distance [m]"}</text>
      <text transform={`translate(18 ${top + plotHeight / 2}) rotate(-90)`} textAnchor="middle" fill="currentColor" fontSize="13">{es ? "Profundidad positiva hacia abajo [m]" : "Depth positive downward [m]"}</text>
      {shown.map((point, index) => <circle key={index} cx={left + ((point.distance_m - xMin) / Math.max(1e-12, xMax - xMin)) * plotWidth} cy={top + (point.depth_m / yMax) * plotHeight} r="2.2" fill="currentColor" opacity="0.48"><title>{`${fmt(point.distance_m)} m · ${fmt(point.depth_m)} m depth`}</title></circle>)}
    </svg>
    {shown.length < candidates.length && <p>{es ? `Se muestran ${shown.length.toLocaleString()} de ${candidates.length.toLocaleString()} candidatos; la exportación conserva todos.` : `Showing ${shown.length.toLocaleString()} of ${candidates.length.toLocaleString()} candidates; export retains all candidates.`}</p>}
  </figure>;
}

function WernerClusterSection({ clusters, es, lineId }: { clusters: WernerCluster[]; es: boolean; lineId: string }) {
  if (!clusters.length) return null;
  const width = 960, height = 360, left = 76, right = 24, top = 24, bottom = 58;
  const xMin = Math.min(...clusters.map(point => point.distance_m));
  const xMax = Math.max(...clusters.map(point => point.distance_m));
  const yMax = Math.max(1, ...clusters.map(point => point.depth_m)) * 1.05;
  const plotWidth = width - left - right, plotHeight = height - top - bottom;
  const maxPopulation = Math.max(...clusters.map(point => point.candidate_count));
  const ticks = Array.from({ length: 5 }, (_, i) => i / 4);
  const fmt = (value: number) => new Intl.NumberFormat(es ? "es-CL" : "en-US", { maximumSignificantDigits: 4 }).format(value);
  const strongest = [...clusters].sort((a, b) => b.candidate_count - a.candidate_count || a.distance_m - b.distance_m).slice(0, 8);
  return <section className="project-note" data-testid="frenchman-msw-clusters">
    <h4>{es ? "Resumen de soporte entre ventanas" : "Repeated-window support summary"}</h4>
    <p>{es
      ? "Cada círculo es el centroide aritmético de un componente conexo. El tamaño refleja el número de raíces; el color indica si alcanza cinco. La conectividad usa distancia euclidiana ≤ 0,15 × la menor profundidad del par. El agrupamiento es dependiente del orden relacional por componentes y puede encadenar raíces: no es una incertidumbre espacial ni un contorno geológico."
      : "Each circle is the arithmetic centroid of one connected component. Size encodes root count; colour shows whether it reaches five. Links use Euclidean distance ≤ 0.15 × the shallower pair depth. Connected components can chain roots, so this is neither spatial uncertainty nor a geological boundary."}</p>
    <figure className="science-plot">
      <figcaption><span>{lineId} · {es ? "centroides de grupos MSW" : "MSW cluster centroids"}</span><output>{es ? "m · conteo" : "m · count"}</output></figcaption>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={es ? "Centroides y soporte de grupos de raíces MSW" : "MSW root cluster centroids and support"} preserveAspectRatio="xMidYMid meet" style={{ display: "block", width: "100%", height: "auto", color: "var(--color-fg, currentColor)" }}>
        {ticks.map(tick => <g key={tick}>
          <line x1={left} x2={width - right} y1={top + plotHeight * tick} y2={top + plotHeight * tick} stroke="currentColor" opacity={0.18}/>
          <text x={left - 10} y={top + plotHeight * tick + 4} textAnchor="end" fill="currentColor" fontSize="12">{fmt(yMax * tick)}</text>
          <line x1={left + plotWidth * tick} x2={left + plotWidth * tick} y1={top} y2={top + plotHeight} stroke="currentColor" opacity={0.12}/>
          <text x={left + plotWidth * tick} y={height - 25} textAnchor="middle" fill="currentColor" fontSize="12">{fmt(xMin + (xMax - xMin) * tick)}</text>
        </g>)}
        <text x={left + plotWidth / 2} y={height - 4} textAnchor="middle" fill="currentColor" fontSize="13">{es ? "Distancia acumulada en trayectoria [m]" : "Cumulative measured-path distance [m]"}</text>
        <text transform={`translate(18 ${top + plotHeight / 2}) rotate(-90)`} textAnchor="middle" fill="currentColor" fontSize="13">{es ? "Profundidad positiva hacia abajo [m]" : "Depth positive downward [m]"}</text>
        {clusters.map((cluster, index) => <circle key={index}
          cx={left + ((cluster.distance_m - xMin) / Math.max(1e-12, xMax - xMin)) * plotWidth}
          cy={top + (cluster.depth_m / yMax) * plotHeight}
          r={3 + 7 * Math.sqrt(cluster.candidate_count / maxPopulation)}
          fill={cluster.retained_by_minimum ? "var(--color-accent, currentColor)" : "transparent"}
          stroke="currentColor" strokeWidth="1.4" opacity={cluster.retained_by_minimum ? 0.9 : 0.45}>
          <title>{`${fmt(cluster.distance_m)} m · ${fmt(cluster.depth_m)} m · ${cluster.candidate_count} ${es ? "raíces" : "roots"} · ${cluster.retained_by_minimum ? (es ? "cumple mínimo" : "meets minimum") : (es ? "bajo mínimo" : "below minimum")}`}</title>
        </circle>)}
      </svg>
    </figure>
    <div className="table-wrap"><table><thead><tr><th>{es ? "Distancia [m]" : "Distance [m]"}</th><th>{es ? "Profundidad +abajo [m]" : "Depth +down [m]"}</th><th>{es ? "Raíces" : "Roots"}</th><th>{es ? "Rango horizontal [m]" : "Horizontal span [m]"}</th><th>{es ? "Rango vertical [m]" : "Vertical span [m]"}</th><th>{es ? "Mínimo 5" : "Minimum 5"}</th></tr></thead><tbody>{strongest.map((cluster, index) => <tr key={index}><td>{fmt(cluster.distance_m)}</td><td>{fmt(cluster.depth_m)}</td><td>{cluster.candidate_count}</td><td>{fmt(cluster.distance_spread_m)}</td><td>{fmt(cluster.depth_spread_m)}</td><td>{cluster.retained_by_minimum ? (es ? "Sí" : "Yes") : (es ? "No" : "No")}</td></tr>)}</tbody></table></div>
    {clusters.length > strongest.length && <p>{es ? `Se listan los ${strongest.length} grupos con mayor soporte; la exportación conserva los ${clusters.length}.` : `Showing the ${strongest.length} highest-support groups; the export retains all ${clusters.length}.`}</p>}
  </section>;
}

function SurveyMap({ overview, selected, onSelect, es }: {
  overview: FrenchmanOverview; selected: string; onSelect: (line: string) => void; es: boolean;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const points = overview.profiles.flatMap(profile => profile.preview_samples);
  const xmin = Math.min(...points.map(point => point.easting_m)), xmax = Math.max(...points.map(point => point.easting_m));
  const ymin = Math.min(...points.map(point => point.northing_m)), ymax = Math.max(...points.map(point => point.northing_m));
  const width = 1000, height = 620, left = 76, right = 25, top = 30, bottom = 60;
  const xspan = Math.max(1e-9, xmax - xmin), yspan = Math.max(1e-9, ymax - ymin);
  const scale = Math.min((width - left - right) / xspan, (height - top - bottom) / yspan);
  const plotWidth = xspan * scale, plotHeight = yspan * scale;
  const offsetX = left + ((width - left - right) - plotWidth) / 2;
  const offsetY = top + ((height - top - bottom) - plotHeight) / 2;
  const project = (point: { easting_m: number; northing_m: number }) => [
    offsetX + (point.easting_m - xmin) * scale,
    height - bottom - offsetY + top - (point.northing_m - ymin) * scale,
  ] as const;
  return <section className="project-note" data-testid="frenchman-survey-map">
    <h2>{t("Ground traverses and connectors", "Líneas terrestres y conectores")}</h2>
    <p>{t("NAD27 / UTM zone 11N. Every path is in source acquisition order; the map samples each measured path only for display. No raster, regular grid, tie-line classification, or interpolated field is implied.", "NAD27 / UTM zona 11N. Cada trayectoria respeta el orden de adquisición fuente; el mapa muestrea cada trayectoria solo para visualizar. No implica ráster, grilla regular, clasificación de líneas de amarre ni campo interpolado.")} {overview.coordinate_reference}</p>
    <label className="select-control"><span>{t("USGS traverse or connector", "Línea o conector USGS")}</span><select className="select" value={selected} onChange={event => onSelect(event.target.value)}>
      {overview.profiles.map(profile => <option key={profile.line_id} value={profile.line_id}>{MAIN_LINES.has(profile.line_id) ? t("Traverse", "Línea") : t("Connector", "Conector")} {profile.line_id} · n={profile.sample_count.toLocaleString(es ? "es-CL" : "en-US")}</option>)}
    </select></label>
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={t("Measured ground-magnetic traverse network", "Red medida de perfiles de magnetometría terrestre")} data-testid="frenchman-map-svg">
      <path d={`M${left},${height-bottom}H${width-right} M${left},${height-bottom}V${top}`} fill="none" stroke="currentColor" strokeOpacity=".4"/>
      {overview.profiles.map(profile => {
        const path = profile.preview_samples.map(point => project(point).map(value => value.toFixed(1)).join(",")).join(" ");
        const selectedLine = profile.line_id === selected;
        const [labelX, labelY] = project(profile.preview_samples[Math.floor(profile.preview_samples.length / 2)]);
        return <g key={profile.line_id} role="button" tabIndex={0} aria-label={`${t("Select line", "Seleccionar línea")} ${profile.line_id}`} onClick={() => onSelect(profile.line_id)} onKeyDown={event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); onSelect(profile.line_id); } }}>
          <polyline points={path} fill="none" stroke={selectedLine ? "var(--color-accent)" : MAIN_LINES.has(profile.line_id) ? "var(--color-fg-subtle)" : "var(--color-fg)"} strokeWidth={selectedLine ? 3.2 : MAIN_LINES.has(profile.line_id) ? 1.5 : 1.2} strokeDasharray={MAIN_LINES.has(profile.line_id) ? undefined : "6 4"} opacity={selectedLine ? 1 : .68}/>
          <circle cx={labelX} cy={labelY} r={selectedLine ? 4 : 2.5} fill={selectedLine ? "var(--color-accent)" : "var(--color-fg-subtle)"}/>
          <text x={labelX + 6} y={labelY - 5} fill="currentColor" fontSize="13">{profile.line_id}</text>
          <title>{`${profile.line_id} · ${profile.sample_count.toLocaleString(es ? "es-CL" : "en-US")} ${t("source observations", "observaciones fuente")}${MAIN_LINES.has(profile.line_id) ? "" : ` · ${t("connector", "conector")}`}`}</title>
        </g>;
      })}
      <text x={(left + width - right) / 2} y={height - 15} textAnchor="middle" fill="currentColor">{t("Easting [m]", "Este [m]")}</text>
      <text x="18" y={(top + height - bottom) / 2} textAnchor="middle" transform={`rotate(-90 18 ${(top + height - bottom) / 2})`} fill="currentColor">{t("Northing [m]", "Norte [m]")}</text>
    </svg>
    <p>{t("This map path uses deterministic source-order preview samples only; it is not a processed or gridded field. The selected profile download retains every observation.", "La trayectoria del mapa usa únicamente muestras de vista previa deterministas en orden fuente; no es un campo procesado ni interpolado en grilla. La descarga del perfil seleccionado conserva todas las observaciones.")}</p>
  </section>;
}

export function FrenchmanFlatWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [manifest, setManifest] = useState<FrenchmanProfileManifest | null>(null);
  const [overview, setOverview] = useState<FrenchmanOverview | null>(null);
  const [lineId, setLineId] = useState("A");
  const [channel, setChannel] = useState<Channel>("Diurnal_nT");
  const [rows, setRows] = useState<FrenchmanObservation[]>([]);
  const [csvText, setCsvText] = useState("");
  const [sampleIndex, setSampleIndex] = useState(0);
  const [problem, setProblem] = useState("");
  const [manifestBusy, setManifestBusy] = useState(true);
  const [profileBusy, setProfileBusy] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      try {
        const [nextManifest, nextOverview] = await Promise.all([
          fetchPinnedJson<FrenchmanProfileManifest>(MANIFEST_PATH, 16_384, artifactIndex.manifest.bytes, artifactIndex.manifest.sha256, controller.signal),
          fetchPinnedJson<FrenchmanOverview>(OVERVIEW_PATH, 1_500_000, artifactIndex.overview.bytes, artifactIndex.overview.sha256, controller.signal),
        ]);
        if (nextManifest.schema !== "inverse-earth.usgs-frenchman-flat-profile-bundle/v1" ||
            nextManifest.records !== 622185 || nextManifest.profile_count !== 29 ||
            nextOverview.schema !== "inverse-earth.usgs-frenchman-flat-map-overview/v1" ||
            nextOverview.source_sha256 !== nextManifest.source_sha256 || nextOverview.profiles.length !== nextManifest.profile_count) {
          throw new Error("The Frenchman Flat source manifests do not agree with the reviewed survey inventory.");
        }
        setManifest(nextManifest); setOverview(nextOverview);
      } catch (error) {
        if (!controller.signal.aborted) setProblem(error instanceof Error ? error.message : String(error));
      } finally { if (!controller.signal.aborted) setManifestBusy(false); }
    })();
    return () => controller.abort();
  }, []);

  const profileRef = manifest?.profiles.find(profile => profile.line_id === lineId);
  useEffect(() => {
    if (!manifest || !profileRef) return;
    const controller = new AbortController();
    let active = true;
    setProfileBusy(true); setProblem(""); setRows([]); setCsvText(""); setSampleIndex(0);
    void (async () => {
      try {
        const response = await fetch(`${appBase}data/field/frenchman-flat/${profileRef.path}`, { signal: controller.signal, cache: "no-cache" });
        if (!response.ok) throw new Error(`HTTP ${response.status} while loading traverse ${profileRef.line_id}.`);
        const received = new Uint8Array(await response.arrayBuffer());
        // Static servers may transparently decode Content-Encoding: gzip.
        const text = await verifyFrenchmanProfilePayload(received, profileRef, artifactIndex.maximum_profile_uncompressed_bytes);
        const parsed = parseFrenchmanProfileCsv(text, profileRef.line_id, profileRef.records);
        if (active) { setRows(parsed); setCsvText(text); }
      } catch (error) {
        if (active && !controller.signal.aborted) setProblem(error instanceof Error ? error.message : String(error));
      } finally { if (active) setProfileBusy(false); }
    })();
    return () => { active = false; controller.abort(); };
  }, [manifest, lineId, profileRef]);

  const distance = useMemo(() => cumulativeFrenchmanDistance(rows), [rows]);
  const value = useMemo(() => rows.map(row => channel === "closure"
    ? row.Mag_nT === null || row.BaseMag_nT === null || row.Diurnal_nT === null || row.Mag_nT === 0 ? null : row.Mag_nT - row.BaseMag_nT - row.Diurnal_nT
    : row[channel]), [rows, channel]);
  const gradient = useMemo(() => nonuniformProfileDerivative(distance, value), [distance, value]);
  const current = rows[Math.min(sampleIndex, Math.max(rows.length - 1, 0))];
  const selectedProfile = overview?.profiles.find(profile => profile.line_id === lineId);
  const derivativeValues = gradient.filter((item): item is number => item !== null);
  const finiteField = value.filter((item): item is number => item !== null);
  const closure = manifest?.channel_closure;
  const mainLine = MAIN_LINES.has(lineId);

  return <div className="page-body wide workbench processing-workbench" data-testid="frenchman-flat-workbench">
    <aside className={`instrument-sidebar processing-sidebar ${mobileOpen ? "expanded" : ""}`}>
      <div className="instrument-brand"><span className="small-caps">{t("USGS FIELD DATA · PROFILE ANALYSIS", "DATOS DE CAMPO USGS · ANÁLISIS DE PERFILES")}</span><h1>{t("Frenchman Flat, Nevada", "Frenchman Flat, Nevada")}</h1></div>
      <button className="btn mobile-controls-toggle" aria-expanded={mobileOpen} onClick={() => setMobileOpen(value => !value)}>{t("Survey and channel controls", "Controles de línea y canal")}</button>
      <div className="processing-controls">
        <button className="btn" onClick={onCurated}>{t("Curated experiments", "Experimentos curados")}</button>
        <label className="select-control"><span>{t("Measured survey profile", "Perfil medido del levantamiento")}</span><select className="select" value={lineId} onChange={event => setLineId(event.target.value)} disabled={!manifest}>{manifest?.profiles.map(profile => <option key={profile.line_id} value={profile.line_id}>{MAIN_LINES.has(profile.line_id) ? t("Traverse", "Línea") : t("Connector", "Conector")} {profile.line_id} · n={profile.records.toLocaleString(es ? "es-CL" : "en-US")}</option>)}</select></label>
        <label className="select-control"><span>{t("Source field channel or closure", "Canal de campo o cierre")}</span><select className="select" value={channel} onChange={event => setChannel(event.target.value as Channel)}>{(Object.keys(CHANNELS) as Channel[]).map(key => <option key={key} value={key}>{t(CHANNELS[key][0], CHANNELS[key][1])}</option>)}</select></label>
        <button className="btn" disabled={!csvText || profileBusy} onClick={() => downloadText(`USGS-Frenchman-Flat-${lineId}-normalized-profile.csv`, csvText, "text/csv;charset=utf-8")}>{t("Download full selected profile CSV", "Descargar CSV completo del perfil")}</button>
        {manifestBusy && <p role="status">{t("Verifying pinned survey catalog…", "Verificando el catálogo fijado…")}</p>}
        {profileBusy && <p role="status">{t("Verifying and opening every observation in this profile…", "Verificando y abriendo todas las observaciones del perfil…")}</p>}
        {problem && <p role="alert">{problem}</p>}
        {profileRef && <p className="plot-note">{t("Compressed profile", "Perfil comprimido")} {profileRef.bytes.toLocaleString(es ? "es-CL" : "en-US")} B · SHA-256 <code>{profileRef.sha256}</code></p>}
      </div>
    </aside>
    <main className="instrument-main processing-main" aria-label={t("Frenchman Flat measured data analysis", "Análisis de datos medidos de Frenchman Flat")}>
      <header className="processing-status"><strong>{t("Observed ground survey", "Levantamiento terrestre observado")}</strong><span>{manifest?.records.toLocaleString(es ? "es-CL" : "en-US") ?? "622,185"} {t("source rows across 29 source profiles", "filas fuente en 29 perfiles fuente")}</span></header>
      {(manifestBusy || !manifest || !overview) ? <p role="status">{t("Loading the source-bound survey inventory…", "Cargando el inventario del levantamiento fijado a la fuente…")}</p> : <>
        <section className="processing-summary"><span>{t("Reported channel closure MAE", "MAE del cierre de canales informado")} {number(closure?.closure_mae_nT ?? null, es)} nT</span><span>{t("Within 0.01 nT", "Dentro de 0,01 nT")} {closure?.closure_within_0_01_nT.toLocaleString(es ? "es-CL" : "en-US")}/{closure?.valid_closure_count.toLocaleString(es ? "es-CL" : "en-US")}</span><span>{t("Selected-profile field observations", "Observaciones de campo del perfil")}: {rows.length.toLocaleString(es ? "es-CL" : "en-US")}</span><span>{t("Unique path length", "Longitud de trayectoria única")} {number(distance.at(-1) ?? 0, es)} m</span></section>
        <SurveyMap overview={overview} selected={lineId} onSelect={setLineId} es={es}/>
        <section className="project-note" data-testid="frenchman-profile-analysis">
          <h2>{t("Measured field along the selected traverse", "Campo medido a lo largo del perfil seleccionado")}</h2>
          <p>{mainLine ? t("This is one of the 23 report traverses A–W.", "Este es uno de los 23 perfiles del informe, A–W.") : t("This is one of six source connectors. The report's interpreted traverse workflow is not transferred to connectors by assumption.", "Este es uno de seis conectores fuente. El flujo de interpretación del informe no se transfiere a los conectores por suposición.")}</p>
          {rows.length > 0 && <Plot x={distance} series={[{ name: t(CHANNELS[channel][0], CHANNELS[channel][1]), values: value.map(item => item ?? Number.NaN) }]} title={`${lineId} · ${t(CHANNELS[channel][0], CHANNELS[channel][1])}`} xLabel={t("Cumulative distance in acquisition order [m]", "Distancia acumulada según orden de adquisición [m]")} yLabel={CHANNELS[channel][2]} interactive selectedIndex={sampleIndex} onSelect={setSampleIndex} pointLabels={rows.map(row => `${lineId} · source line ${row.source_line_number.toLocaleString(es ? "es-CL" : "en-US")}`)}/>}
          <p>{t("Coordinates define cumulative path distance from the source order; no straight-line profile, resampling, levelling, correction, or interpolation is applied.", "Las coordenadas definen la distancia acumulada según el orden fuente; no se aplica perfil recto, remuestreo, nivelación, corrección ni interpolación.")}</p>
        </section>
        <section className="project-note" data-testid="frenchman-profile-derivative">
          <h2>{t("Along-profile finite-difference derivative", "Derivada por diferencias finitas a lo largo del perfil")}</h2>
          <p>{t("The display uses a three-point Lagrange derivative on the measured, nonuniform cumulative distances. Interior weights are derived from the two adjacent sample spacings; the endpoints use the corresponding one-sided three-point formula. Repeated positions or a missing channel inside a stencil are marked unsupported. This is a line-direction diagnostic, not the report's two-dimensional Horizontal Gradient method and not an analytic-signal depth estimate.", "La vista usa una derivada de Lagrange de tres puntos sobre distancias acumuladas medidas y no uniformes. Los pesos interiores se derivan de los dos espaciamientos vecinos; los extremos usan la fórmula unilateral de tres puntos. Posiciones repetidas o un canal faltante dentro de una ventana se marcan sin soporte. Es un diagnóstico direccional del perfil, no el método bidimensional Horizontal Gradient del informe ni una estimación de profundidad por señal analítica.")}</p>
          {rows.length > 0 && <Plot x={distance} series={[{ name: t("Three-point derivative", "Derivada de tres puntos"), values: gradient.map(item => item ?? Number.NaN) }]} title={t("First derivative along measured path", "Primera derivada sobre trayectoria medida")} xLabel={t("Cumulative distance [m]", "Distancia acumulada [m]")} yLabel={t("nT/m", "nT/m")} zeroCentered/>}
          <div className="processing-summary"><span>{t("Supported derivative samples", "Muestras de derivada con soporte")} {derivativeValues.length.toLocaleString(es ? "es-CL" : "en-US")}/{rows.length.toLocaleString(es ? "es-CL" : "en-US")}</span><span>{t("Field samples with numeric values", "Muestras con valor numérico")} {finiteField.length.toLocaleString(es ? "es-CL" : "en-US")}/{rows.length.toLocaleString(es ? "es-CL" : "en-US")}</span><span>{t("Sensor height range", "Rango de altura de sensor")} {number(selectedProfile?.sensor_height_min_m ?? null, es)}–{number(selectedProfile?.sensor_height_max_m ?? null, es)} m</span></div>
        </section>
        <FrenchmanAnalyticSignal es={es} rows={rows} distance={distance} manifest={manifest} profileRef={profileRef} lineId={lineId} mainLine={mainLine}/>
        {current && <>
          <label className="select-control"><span>{t("Exact source observation", "Observación fuente exacta")} {sampleIndex + 1}/{rows.length.toLocaleString(es ? "es-CL" : "en-US")}</span><input type="range" min="0" max={Math.max(0, rows.length - 1)} step="1" value={sampleIndex} onChange={event => setSampleIndex(Number(event.target.value))}/></label>
          <output className="processing-station-readout" data-testid="frenchman-selected-readout">{lineId} · {t("source line", "línea fuente")} {current.source_line_number} · {t("row date", "fecha de fila")} {current.DATE} · {t("date section", "sección de fecha")} {current.source_date_section} · {t("UTC", "UTC")} {current.Time_UTC} · E {number(current.x_UTMmNAD27, es)} m · N {number(current.y_UTMmNAD27, es)} m · {t("sensor height", "altura del sensor")} {number(current.SensorHt_m, es)} m · {t("selected channel", "canal seleccionado")} {number(value[sampleIndex] ?? null, es)} {CHANNELS[channel][2]}</output>
        </>}
        <section className="project-note"><h2>{t("Independent channel-closure check", "Verificación independiente del cierre de canales")}</h2><p>{t("The source defines Diurnal_nT as observed total field minus base field. This page evaluates Mag_nT − BaseMag_nT − Diurnal_nT using all 622,161 rows with numeric, non-sentinel values. It does not replace or alter any source channel.", "La fuente define Diurnal_nT como campo total observado menos campo base. Esta página evalúa Mag_nT − BaseMag_nT − Diurnal_nT con las 622.161 filas que tienen valores numéricos sin centinela. No sustituye ni modifica canales fuente.")}</p><div className="processing-summary"><span>{t("Mean signed residual", "Residual con signo medio")} {number(closure?.closure_mean_nT ?? null, es)} nT</span><span>{t("Mean absolute residual", "Residual absoluto medio")} {number(closure?.closure_mae_nT ?? null, es)} nT</span><span>{t("Maximum absolute residual", "Residual absoluto máximo")} {number(closure?.closure_max_abs_nT ?? null, es)} nT</span><span>{t("Within source-precision threshold", "Dentro del umbral de precisión fuente")} {((closure?.closure_within_0_01_nT ?? 0) / Math.max(1, closure?.valid_closure_count ?? 0) * 100).toFixed(2)}%</span></div></section>
        <section className="project-note"><h2>{t("Published USGS interpretation and method limits", "Interpretación publicada por USGS y límites de método")}</h2><p>{t("The report processed 23 traverse lines with upward continuation of 200 ft, then used Horizontal Gradient (31-point peaks/curvature), Multiple-Source Werner (175-point windows; 15% depth clustering radius; at least five solutions), and Analytic Signal (31-point peak windows). It reports high noise, abundant shallow ambiguous solutions, and explicitly warns that these sparse traverses cannot establish strike or continuity.", "El informe procesó 23 perfiles con continuación ascendente de 200 ft y luego usó Horizontal Gradient (picos/curvatura en ventanas de 31 puntos), Multiple-Source Werner (ventanas de 175 puntos; radio de agrupación del 15% de la profundidad; al menos cinco soluciones) y Analytic Signal (ventanas de pico de 31 puntos). Informa ruido alto, muchas soluciones someras ambiguas y advierte que estos perfiles dispersos no establecen rumbo ni continuidad.")} <a href="https://doi.org/10.3133/ofr20141187" target="_blank" rel="noreferrer">{t("USGS Open-File Report 2014-1187", "Informe USGS Open-File 2014-1187")}</a></p><p>{t("This implementation does not claim PDEPTH parity, reduced-to-pole or pseudogravity reproduction, a geological cross-section, or susceptibility recovery. Normal and reversed magnetized units are reported; an induced-only inversion would impose an unsupported physical model.", "Esta implementación no afirma paridad con PDEPTH, reproducción de reducción al polo o seudogravedad, sección geológica ni recuperación de susceptibilidad. Se informan unidades magnetizadas normales e inversas; una inversión solo inducida impondría un modelo físico sin sustento.")}</p><a href="https://pubs.usgs.gov/of/2014/1187/downloads/FF_Mag_858_lines.xyz" target="_blank" rel="noreferrer">{t("Open the exact USGS source archive", "Abrir el archivo fuente exacto de USGS")}</a> · <button className="btn" type="button" onClick={() => downloadText("USGS-Frenchman-Flat-source-QC-manifest.json", JSON.stringify(manifest, null, 2), "application/json")}>{t("Export source and analysis manifest", "Exportar manifiesto de fuente y análisis")}</button></section>
        <details className="processing-provenance"><summary>{t("Source identity, channel contracts, and limitations", "Identidad de fuente, contratos de canal y límites")}</summary><p>{manifest.citation}</p><p>{t("Original provider bytes", "Bytes originales del proveedor")} {manifest.source_bytes.toLocaleString(es ? "es-CL" : "en-US")} · SHA-256 <code>{manifest.source_sha256}</code></p><p>{t("Public-domain attributed source", "Fuente de dominio público con atribución")} · {t("Each profile CSV retains every normalized row in original provider order; source_line_number is strictly increasing within the original archive.", "Cada CSV de perfil conserva todas las filas normalizadas en el orden original del proveedor; source_line_number aumenta estrictamente dentro del archivo original.")}</p>{manifest.limitations.map(item => <p key={item}>{item}</p>)}</details>
      </>}
    </main>
  </div>;
}
