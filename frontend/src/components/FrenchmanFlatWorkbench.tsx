import { useEffect, useMemo, useState } from "react";
import { appBase } from "../science";
import artifactIndex from "../data/frenchman-flat-profile-index.json";
import { Plot } from "./ScientificPlots";
import {
  cumulativeFrenchmanDistance, decompressProfile, nonuniformProfileDerivative,
  parseFrenchmanProfileCsv, type FrenchmanObservation, type FrenchmanOverview,
  type FrenchmanProfileManifest,
} from "../api/magnetic-frenchman-flat";

const MANIFEST_PATH = "field/frenchman-flat/manifest.json";
const OVERVIEW_PATH = "field/frenchman-flat/overview.json";
const MAIN_LINES = new Set("A B C D E F G H I J K L M N O P Q R S T U V W".split(" "));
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
        let text: string;
        if (received.byteLength === profileRef.bytes && await sha256(received) === profileRef.sha256) {
          text = decompressProfile(received);
        } else if (received.byteLength === profileRef.uncompressed_bytes &&
                   await sha256(received) === profileRef.uncompressed_sha256) {
          // Static servers may transparently decode Content-Encoding: gzip.
          text = new TextDecoder("utf-8", { fatal: true }).decode(received);
        } else {
          throw new Error("Selected Frenchman Flat profile failed its compressed or transparently decoded byte identity check.");
        }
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
