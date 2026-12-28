import { useEffect, useRef, useState, type ChangeEvent, type PointerEvent } from "react";
import { useShellLang } from "@fasl-work/caos-app-shell";
import { appBase } from "../science";
import {
  PHASE_RATE_HZ, PHASE_SAMPLES, PHASE_THRESHOLD, parseLocalTraceBytes, parseNormalizedF32,
  parsePhaseBenchmark, parsePhaseManifest, sha256, verifiedFetch, type PhaseBenchmark,
  type PhaseManifest, type PhaseManifestEntry,
  type PhaseScores, type PhaseTrace,
} from "../phase-picker";
import { createPhaseSession, type PhaseSession } from "../phase-runtime";
import { runClassicalPhase, type ClassicalPhaseResult } from "../phase-classical";
import { phaseComparisonExport } from "../phase-comparison-export";
import { formatCount, formatNumber } from "../lib/number-format";

const ASSET_BASE = `${appBase}data/phase/stead/`;
const COLORS = ["var(--color-accent)", "var(--color-accent-2)", "var(--color-magenta)"];
const formatTime = (sample: number, es: boolean) => `${formatNumber(sample / PHASE_RATE_HZ, es ? "es-CL" : "en-US", { maximumFractionDigits: 2 })} s`;

function envelope(values: Float32Array, start: number, end: number, plotWidth: number,
                  top: number, height: number, low: number, high: number): string {
  const count = end - start;
  const left = 44, inner = plotWidth - 60;
  const columns = Math.min(Math.round(inner), count);
  const points: string[] = [];
  for (let x = 0; x < columns; x++) {
    const a = start + Math.floor((x * count) / columns);
    const b = start + Math.max(1, Math.floor(((x + 1) * count) / columns));
    let min = Infinity, max = -Infinity;
    for (let i = a; i < Math.min(b, end); i++) {
      min = Math.min(min, values[i]); max = Math.max(max, values[i]);
    }
    const px = left + (x / Math.max(1, columns - 1)) * inner;
    const y = (value: number) => top + (1 - (value - low) / (high - low)) * height;
    points.push(`${x ? "L" : "M"}${String(Math.round(px * 10) / 10)},${String(Math.round(y(min) * 10) / 10)}L${String(Math.round(px * 10) / 10)},${String(Math.round(y(max) * 10) / 10)}`);
  }
  return points.join("");
}

function PhasePlot({ kind, trace, scores, start, duration, cursor, onCursor, record, es }: {
  kind: "waveform" | "scores"; trace: PhaseTrace; scores: PhaseScores | null;
  start: number; duration: number; cursor: number | null; onCursor: (sample: number | null) => void;
  record: PhaseManifestEntry | null; es: boolean;
}) {
  const figure = useRef<HTMLElement>(null);
  const [plotWidth, setPlotWidth] = useState(600);
  useEffect(() => {
    const element = figure.current;
    if (!element) return;
    const observer = new ResizeObserver(() => setPlotWidth(Math.max(280, Math.round(element.clientWidth - 16))));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  const left = 44, right = plotWidth - 16, inner = right - left;
  const beginning = Math.round(start * PHASE_RATE_HZ);
  const end = Math.min(PHASE_SAMPLES, beginning + Math.round(duration * PHASE_RATE_HZ));
  const values = kind === "waveform" ? trace.channels : scores ? [
    scores.probabilities.subarray(0, PHASE_SAMPLES),
    scores.probabilities.subarray(PHASE_SAMPLES, 2 * PHASE_SAMPLES),
    scores.probabilities.subarray(2 * PHASE_SAMPLES),
  ] : null;
  const names = kind === "waveform" ? ["E", "N", "Z"] : ["N", "P", "S"];
  const analyst = record ? { P: record.analyst_p_s, S: record.analyst_s_s } : trace.analystReference;
  const visible = (sample: number | null) => sample !== null && sample >= beginning && sample < end;
  const x = (sample: number) => left + ((sample - beginning) / Math.max(1, end - beginning - 1)) * inner;
  const markers = scores && kind === "scores" ? [
    { label: "P", sample: scores.picks.P, color: COLORS[1], dashed: false },
    { label: "S", sample: scores.picks.S, color: COLORS[2], dashed: false },
    { label: es ? "P analista" : "analyst P", sample: analyst?.P == null ? null : Math.round(analyst.P * 100), color: COLORS[1], dashed: true },
    { label: es ? "S analista" : "analyst S", sample: analyst?.S == null ? null : Math.round(analyst.S * 100), color: COLORS[2], dashed: true },
  ] : [];
  const height = kind === "waveform" ? 320 : 250;
  const pointer = (event: PointerEvent<SVGSVGElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    const pixel = ((event.clientX - rect.left) / rect.width) * plotWidth;
    onCursor(Math.max(beginning, Math.min(end - 1, beginning + Math.round(((pixel - left) / inner) * (end - beginning - 1)))));
  };
  return <figure ref={figure} className="phase-plot">
    <figcaption>
      <strong>{kind === "waveform" ? (es ? "Forma de onda E/N/Z" : "E/N/Z waveform") : (es ? "Puntajes N/P/S" : "N/P/S scores")}</strong>
      <output>{cursor !== null && values
        ? `${formatTime(cursor, es)} · ${names.map((name, i) => `${name} ${formatNumber(values[i][cursor], es ? "es-CL" : "en-US", { maximumFractionDigits: 3 })}`).join(" · ")}`
        : kind === "waveform" ? (es ? "Amplitud normalizada, sin dimensión" : "Normalized amplitude, dimensionless")
          : (es ? "Puntaje softmax, sin calibrar" : "Softmax score, uncalibrated")}</output>
    </figcaption>
    <svg viewBox={`0 0 ${plotWidth} ${height}`} role="img"
      aria-label={kind === "waveform" ? (es ? "Tres componentes medidas E N Z" : "Three measured E N Z components") : (es ? "Puntajes N P S calculados en navegador" : "Browser-computed N P S scores")}
      onPointerMove={pointer}>
      {kind === "waveform" ? names.map((name, i) => {
        const top = 19 + i * 99;
        return <g key={name}>
          <line x1={left} x2={right} y1={top + 47} y2={top + 47} className="chart-grid" />
          <text x="10" y={top + 51} className="phase-axis-label">{name}</text>
          {values && <path d={envelope(values[i], beginning, end, plotWidth, top, 94, -1.05, 1.05)} fill="none" stroke={COLORS[i]} strokeWidth="1.3" />}
        </g>;
      }) : <>
        {[0, 0.5, 0.8, 1].map(level => <g key={level}>
          <line x1={left} x2={right} y1={215 - level * 185} y2={215 - level * 185} className="chart-grid" />
          <text x={left - 6} y={219 - level * 185} textAnchor="end">{formatNumber(level, es ? "es-CL" : "en-US", { maximumFractionDigits: 1 })}</text>
        </g>)}
        <line x1={left} x2={right} y1={215 - PHASE_THRESHOLD * 185} y2={215 - PHASE_THRESHOLD * 185} className="phase-threshold" />
        {values?.map((series, i) => <path key={names[i]}
          d={envelope(series, beginning, end, plotWidth, 30, 185, 0, 1)} fill="none" stroke={COLORS[i]} strokeWidth="1.5" />)}
        {markers.filter(marker => visible(marker.sample)).map(marker => <g key={marker.label}>
          <line x1={x(marker.sample!)} x2={x(marker.sample!)} y1="25" y2="215" stroke={marker.color}
            strokeWidth="1.5" strokeDasharray={marker.dashed ? "4 4" : undefined} />
          {!marker.dashed && <text x={x(marker.sample!) + 3} y="38" fill={marker.color} className="phase-marker-label">{marker.label}</text>}
        </g>)}
      </>}
      {[0, 0.5, 1].map(fraction => <text key={fraction} x={left + fraction * inner} y={height - 6}
        textAnchor={fraction === 0 ? "start" : fraction === 1 ? "end" : "middle"}>
        {formatNumber(start + fraction * duration, es ? "es-CL" : "en-US", { maximumFractionDigits: 1 })} s
      </text>)}
      {visible(cursor) && <line x1={x(cursor!)} x2={x(cursor!)} y1="15" y2={height - 27} className="cursor-line" />}
    </svg>
    <div className="phase-legend">{names.map((name, i) => <span key={name}><i style={{ background: COLORS[i] }} />{name}</span>)}
      {kind === "scores" && <span>{es ? "Línea punteada: analista · línea horizontal: 0,8" : "Dashed: analyst · horizontal line: 0.8"}</span>}
      <span>{es ? "Eje horizontal: tiempo desde inicio [s]" : "Horizontal axis: seconds from window start [s]"}</span>
    </div>
  </figure>;
}

function message(error: unknown): string { return error instanceof Error ? error.message : String(error); }

export function ClassicalPlot({ result, start, duration, cursor, onCursor, es }: {
  result: ClassicalPhaseResult; start: number; duration: number; cursor: number | null; onCursor: (sample: number | null) => void; es: boolean;
}) {
  const first = Math.round(start * PHASE_RATE_HZ), last = Math.min(PHASE_SAMPLES, first + Math.round(duration * PHASE_RATE_HZ));
  const maximum = Math.max(3, ...result.characteristic.subarray(first, last));
  const x = (i: number) => 44 + (i - first) / Math.max(1, last - first - 1) * 740;
  const y = (v: number) => 172 - v / maximum * 150;
  return <figure className="phase-plot">
    <figcaption><strong>{es ? "M08 · razón STA/LTA" : "M08 · STA/LTA ratio"}</strong>
      <output>{cursor !== null && cursor >= first && cursor < last
        ? `${formatTime(cursor, es)} · STA/LTA ${formatNumber(result.characteristic[cursor], es ? "es-CL" : "en-US", { maximumFractionDigits: 5 })}`
        : es ? "Razón de energía tricomponente · sin dimensión" : "Three-component energy ratio · dimensionless"}</output></figcaption>
    <svg viewBox="0 0 800 205" role="img" aria-label={es ? "Razón STA/LTA calculada" : "Computed STA/LTA ratio"}
      onPointerMove={event=>{const rect=event.currentTarget.getBoundingClientRect();const px=(event.clientX-rect.left)/rect.width*800;
        onCursor(Math.max(first,Math.min(last-1,first+Math.round((px-44)/740*Math.max(1,last-first-1)))));}}>
      {[0, 2.5, maximum].map((v, i) => <g key={i}><line x1="44" x2="784" y1={y(v)} y2={y(v)} className={i === 1 ? "phase-threshold" : "chart-grid"} />
        <text x="42" y={y(v) + 4} textAnchor="end">{formatNumber(v, es ? "es-CL" : "en-US", { maximumFractionDigits: 1 })}</text></g>)}
      <path d={envelope(Float32Array.from(result.characteristic), first, last, 800, 22, 150, 0, maximum)} fill="none" stroke={COLORS[0]} strokeWidth="1.5" />
      {cursor !== null && cursor >= first && cursor < last && <line x1={x(cursor)} x2={x(cursor)} y1="22" y2="172" className="cursor-line" />}
      {(["P", "S"] as const).map(phase => {
        const time = result.picks[phase], i = time === null ? -1 : Math.round(time * PHASE_RATE_HZ);
        return i >= first && i < last ? <g key={phase}><line x1={x(i)} x2={x(i)} y1="22" y2="172" stroke={COLORS[phase === "P" ? 1 : 2]} strokeWidth="2" />
          <text x={x(i) + 3} y="18" className="phase-marker-label">{phase}</text></g> : null;
      })}
      {[0, 0.5, 1].map(f => <text key={f} x={44 + f * 740} y="197" textAnchor={f === 0 ? "start" : f === 1 ? "end" : "middle"}>
        {formatNumber(start + f * duration, es ? "es-CL" : "en-US", { maximumFractionDigits: 1 })} s</text>)}
    </svg>
    <div className="phase-legend"><span>{es ? "Umbral 2,5 · STA 0,12 s · LTA 1,2 s · separación 0,4 s" : "Threshold 2.5 · STA 0.12 s · LTA 1.2 s · separation 0.4 s"}</span></div>
  </figure>;
}

export function PhasePickerPanel() {
  const es = useShellLang() === "es";
  const t = (en: string, sp: string) => es ? sp : en;
  const session = useRef<PhaseSession | null>(null);
  const operation = useRef(0);
  const [manifest, setManifest] = useState<PhaseManifest | null>(null);
  const [benchmark, setBenchmark] = useState<PhaseBenchmark | null>(null);
  const [modelHash, setModelHash] = useState("");
  const [modelSource, setModelSource] = useState<"curated" | "local" | null>(null);
  const [traceChoice, setTraceChoice] = useState("local");
  const [localTrace, setLocalTrace] = useState<PhaseTrace | null>(null);
  const [localIdentity, setLocalIdentity] = useState<{ filename: string; bytes: number; sha256: string } | null>(null);
  const [trace, setTrace] = useState<PhaseTrace | null>(null);
  const [scores, setScores] = useState<PhaseScores | null>(null);
  const [classical, setClassical] = useState<ClassicalPhaseResult | null>(null);
  const [elapsedMs, setElapsedMs] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [windowSeconds, setWindowSeconds] = useState(60);
  const [windowStart, setWindowStart] = useState(0);
  const [cursor, setCursor] = useState<number | null>(null);
  useEffect(() => { setCursor(Math.round(windowStart * PHASE_RATE_HZ)); }, [trace, windowStart, windowSeconds]);
  const record = manifest && traceChoice !== "local" ? manifest.records[Number(traceChoice)] ?? null : null;
  useEffect(() => () => { operation.current++; void session.current?.release(); }, []);

  async function installModel(bytes: ArrayBuffer, source: "curated" | "local", expectedHash?: string) {
    const digest = await sha256(bytes);
    if (expectedHash && digest !== expectedHash) throw new Error("ONNX SHA-256 differs from the asset manifest");
    const next = await createPhaseSession(bytes);
    const old = session.current;
    session.current = next;
    void old?.release();
    setModelHash(digest);
    setModelSource(source);
    setScores(null); setTrace(null); setElapsedMs(null);
  }

  async function loadCurated() {
    const ticket = ++operation.current;
    setBusy(true); setError(""); setScores(null); setTrace(null);
    try {
      const response = await fetch(`${ASSET_BASE}manifest.json`, { credentials: "same-origin", cache: "no-store" });
      if (!response.ok) throw new Error(`Curated M13 assets are unavailable (HTTP ${response.status})`);
      const parsed = parsePhaseManifest(await response.json());
      const bytes = await verifiedFetch(`${ASSET_BASE}${parsed.model.file}`, parsed.model.sha256);
      if (bytes.byteLength !== parsed.model.bytes) throw new Error("ONNX model byte count differs from the manifest");
      const benchmarkBytes = await verifiedFetch(`${ASSET_BASE}${parsed.benchmark.file}`, parsed.benchmark.sha256);
      const heldout = parsePhaseBenchmark(JSON.parse(new TextDecoder().decode(benchmarkBytes)), parsed);
      if (ticket !== operation.current) return;
      await installModel(bytes, "curated", parsed.model.sha256);
      if (ticket !== operation.current) return;
      setManifest(parsed); setBenchmark(heldout); setTraceChoice("0");
    } catch (cause) { if (ticket === operation.current) setError(message(cause)); }
    finally { if (ticket === operation.current) setBusy(false); }
  }

  async function localModelChanged(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    const ticket = ++operation.current;
    setBusy(true); setError(""); setScores(null);
    try {
      if (!file.name.toLowerCase().endsWith(".onnx") || file.size === 0 || file.size > 100_000_000)
        throw new Error("Supply a nonempty .onnx model no larger than 100 MB");
      await installModel(await file.arrayBuffer(), "local");
      setBenchmark(null);
    } catch (cause) { if (ticket === operation.current) setError(message(cause)); }
    finally { if (ticket === operation.current) setBusy(false); }
  }

  async function localTraceChanged(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setError(""); setScores(null); setTrace(null); setTraceChoice("local"); setLocalIdentity(null); setLocalTrace(null);
    try {
      if (!file.name.toLowerCase().endsWith(".json") || file.size === 0 || file.size > 2_000_000)
        throw new Error("Supply a trace JSON file no larger than 2 MB");
      const bytes = await file.arrayBuffer();
      const parsed = parseLocalTraceBytes(new Uint8Array(bytes));
      const digest = await sha256(bytes);
      setLocalIdentity({ filename: file.name, bytes: bytes.byteLength, sha256: digest });
      setLocalTrace(parsed);
    } catch (cause) { setLocalTrace(null); setError(message(cause)); }
  }

  async function run() {
    if (!session.current || (traceChoice === "local" && !localTrace) || record?.status === "qc-rejected") return;
    const ticket = ++operation.current;
    setBusy(true); setError(""); setScores(null); setTrace(null); setElapsedMs(null);
    try {
      let selected = localTrace;
      if (record) {
        const bytes = await verifiedFetch(`${ASSET_BASE}${record.waveform_file}`, record.waveform_sha256!);
        selected = parseNormalizedF32(bytes, record);
      }
      if (!selected) throw new Error("Select a valid trace before inference");
      const started = performance.now();
      const result = await session.current.run(selected);
      const inferenceMs = performance.now() - started;
      const baseline = runClassicalPhase(selected);
      if (ticket !== operation.current) return;
      setTrace(selected); setScores(result); setClassical(baseline); setElapsedMs(inferenceMs);
      setWindowStart(0); setWindowSeconds(60);
    } catch (cause) { if (ticket === operation.current) setError(message(cause)); }
    finally { if (ticket === operation.current) setBusy(false); }
  }

  function exportScores() {
    if (!scores || !trace) return;
    const bytes = new ArrayBuffer(scores.probabilities.length * 4);
    const view = new DataView(bytes);
    scores.probabilities.forEach((value, i) => view.setFloat32(i * 4, value, true));
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([bytes], { type: "application/octet-stream" }));
    link.download = `${trace.traceId.replace(/[^a-zA-Z0-9._-]/g, "_")}-browser-probabilities.f32`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30_000);
  }

  async function exportComparison() {
    if (!scores || !trace || !classical || !modelSource) return;
    try {
      const result = await phaseComparisonExport(trace, scores, classical, { sha256: modelHash, source: modelSource },
        record ? { P: record.analyst_p_s, S: record.analyst_s_s } : trace.analystReference ?? null,
        record?.waveform_file && record.waveform_sha256
          ? { filename: record.waveform_file, bytes: record.waveform_bytes!, sha256: record.waveform_sha256 }
          : localIdentity);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2) + "\n"], { type: "application/json" }));
      link.download = `${trace.traceId.replace(/[^a-zA-Z0-9._-]/g, "_")}-matched-phases.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30_000);
    } catch (cause) { setError(message(cause)); }
  }

  const labelPick = (phase: "P" | "S") => scores?.picks[phase] === null
    ? scores.reasons[phase] === "ps-separation"
      ? t("abstained: S−P < 0.4 s", "abstención: S−P < 0,4 s")
      : t("abstained: peak < 0.8", "abstención: máximo < 0,8")
    : scores ? `${formatTime(scores.picks[phase]!, es)} · ${formatNumber(scores.peaks[phase], es ? "es-CL" : "en-US", { maximumFractionDigits: 4 })}` : t("not computed", "sin cálculo");

  return <section id="phase-picker" className="phase-picker" aria-label={t("M13 browser phase picker", "Detector de fases M13 en navegador")}>
    <div className="phase-heading">
      <div><span className="small-caps">M13 · ONNX Runtime Web · 100 Hz</span>
        <h2>{t("P/S arrivals from three-component waveforms", "Llegadas P/S desde ondas de tres componentes")}</h2>
        <p>{t("The browser runs the selected ONNX model on a 60 s E/N/Z window. P/S times are candidate arrivals relative to window start. Scores are uncalibrated; a pick is not an event location or ground-velocity measurement.",
          "El navegador ejecuta el modelo ONNX sobre una ventana E/N/Z de 60 s. Los tiempos P/S son llegadas candidatas relativas al inicio. Los puntajes no están calibrados; una marca no localiza el evento ni mide velocidad del suelo.")}</p>
      </div>
      <button className="btn" onClick={loadCurated} disabled={busy}>{t("Load reviewed STEAD assets", "Cargar archivos STEAD revisados")}</button>
    </div>
    <div className="phase-controls">
      <details className="phase-local-files"><summary>{t("Use local model or trace files", "Usar archivos locales de modelo o traza")}</summary>
        <div><label className="select-control"><span>{t("Local ONNX model", "Modelo ONNX local")}</span><input type="file" accept=".onnx" onChange={localModelChanged} disabled={busy} /></label>
        <label className="select-control"><span>{t("Local E/N/Z trace JSON", "Traza JSON E/N/Z local")}</span><input type="file" accept=".json,application/json" onChange={localTraceChanged} disabled={busy} /></label></div>
      </details>
      {manifest && <label className="select-control"><span>{t("Predeclared browser selection (24)", "Selección web predeclarada (24)")}</span>
        <select className="select" aria-label={t("STEAD trace", "Traza STEAD")} value={traceChoice} onChange={event => {
          operation.current++; setTraceChoice(event.target.value); setScores(null); setTrace(null); setError("");
        }}>
          {localTrace && <option value="local">{t("Local trace", "Traza local")}</option>}
          {manifest.records.map((item, index) => <option key={item.trace_id} value={index}>
            {String(index + 1).padStart(2, "0")} · {item.station_id} · {item.category === "noise" ? t("noise", "ruido") : t("earthquake", "sismo")}{item.status === "qc-rejected" ? ` · ${t("QC rejected", "QC rechazada")}` : ""}
          </option>)}
        </select>
      </label>}
      <button className="btn" onClick={run} disabled={busy || !modelHash || (traceChoice === "local" ? !localTrace : record?.status !== "qc-valid")}>{busy ? t("Processing…", "Procesando…") : t("Run browser inference", "Ejecutar inferencia web")}</button>
      <button className="btn" onClick={exportScores} disabled={!scores}>{t("Export N/P/S scores (.f32)", "Exportar puntajes N/P/S (.f32)")}</button>
      <button className="btn" onClick={exportComparison} disabled={!scores || !classical}>{t("Export matched picks (JSON)", "Exportar marcas comparadas (JSON)")}</button>
    </div>
    {error && <p role="alert" className="phase-error">{error}</p>}
    {record?.status === "qc-rejected" && <p role="status" className="phase-error">{t("QC rejected; no waveform asset and no browser inference for this preselected trace:", "QC rechazada; esta traza preseleccionada no tiene archivo de onda ni inferencia web:")} {record.qc_reason}</p>}
    <div className="phase-ledger">
      <p><strong>{t("Model", "Modelo")}:</strong> {modelSource === "curated" ? t("manifest-linked ONNX", "ONNX vinculado al manifiesto") : modelSource === "local" ? t("local file, provenance unverified", "archivo local, procedencia sin verificar") : t("none loaded", "ninguno cargado")}
        {modelHash && <><br /><code>SHA-256 {modelHash}</code></>}</p>
      <p><strong>{t("Trace", "Traza")}:</strong> {record ? `${record.trace_id} · ${record.network}/${record.channel} · ${record.status}` : localTrace ? `${localTrace.traceId} · ${t("local metadata only", "sólo metadatos locales")}` : t("none selected", "ninguna seleccionada")}
        <br />{t("Input: unrestituted counts or normalized counts; no response correction, gap filling or resampling.", "Entrada: conteos sin corregir o normalizados; sin corrección instrumental, relleno de huecos ni remuestreo.")}</p>
      <p><strong>{t("Population", "Población")}:</strong> {manifest ? t("Browser display: 23 QC-valid / 24 selected; one retained QC failure. Full held-out benchmark: 6,000 selected, separate from this display.",
        "Vista web: 23 válidas de 24 seleccionadas; se conserva una falla QC. Benchmark reservado completo: 6.000, separado de esta vista.") : t("No curated held-out population loaded.", "Sin población reservada curada cargada.")}</p>
    </div>
    {manifest && <p className="phase-source">{manifest.source.authors} · {manifest.source.dataset} · <a href={`https://doi.org/${manifest.source.doi}`}>{manifest.source.citation}</a> · <a href={manifest.source.redistribution.license_url}>{manifest.source.redistribution.license}</a> · <a href={`${import.meta.env.BASE_URL}data/phase/stead/${manifest.source.redistribution.attribution_file}`}>{t("Attribution and changes", "Atribución y cambios")}</a>.
      {" "}{manifest.source.modification} {t("The project-trained model is distributed under the same license; no endorsement is implied.", "El modelo entrenado por el proyecto se distribuye bajo la misma licencia; esto no implica respaldo.")}</p>}
    {scores && trace && <>
      <div className="phase-arrivals">
        <div><span>P · {t("candidate", "candidata")}</span><strong>{labelPick("P")}</strong></div>
        <div><span>S · {t("candidate", "candidata")}</span><strong>{labelPick("S")}</strong></div>
        <div><span>{t("Browser inference", "Inferencia web")}</span><strong>{elapsedMs == null ? "" : formatNumber(elapsedMs, es ? "es-CL" : "en-US", { maximumFractionDigits: 0 })} ms</strong></div>
      </div>
      <div className="phase-window-controls">
        <label className="select-control"><span>{t("Linked time sample", "Muestra temporal vinculada")}</span>
          <input type="range" min={Math.round(windowStart * PHASE_RATE_HZ)}
            max={Math.min(PHASE_SAMPLES - 1, Math.round((windowStart + windowSeconds) * PHASE_RATE_HZ) - 1)} step="1"
            value={cursor ?? Math.round(windowStart * PHASE_RATE_HZ)} onChange={e=>setCursor(Number(e.target.value))} />
          <output>{formatTime(cursor ?? Math.round(windowStart * PHASE_RATE_HZ), es)}</output></label>
        <label className="select-control"><span>{t("Display span", "Duración visible")}</span><select className="select" value={windowSeconds} onChange={e => { setWindowSeconds(Number(e.target.value)); setWindowStart(0); }}>
          {[60, 20, 10, 5].map(seconds => <option key={seconds} value={seconds}>{seconds} s</option>)}</select></label>
        <label className="select-control"><span>{t("Display start", "Inicio visible")} · {formatNumber(windowStart, es ? "es-CL" : "en-US", { maximumFractionDigits: 1 })} s</span>
          <input type="range" min="0" max={60 - windowSeconds} step="0.1" value={windowStart} disabled={windowSeconds === 60} onChange={e => setWindowStart(Number(e.target.value))} /></label>
      </div>
      <div className="phase-plots">
        <PhasePlot kind="waveform" trace={trace} scores={scores} start={windowStart} duration={windowSeconds} cursor={cursor} onCursor={setCursor} record={record} es={es} />
        <PhasePlot kind="scores" trace={trace} scores={scores} start={windowStart} duration={windowSeconds} cursor={cursor} onCursor={setCursor} record={record} es={es} />
        {classical && <ClassicalPlot result={classical} start={windowStart} duration={windowSeconds} cursor={cursor} onCursor={setCursor} es={es} />}
      </div>
      {classical && <div className="table-scroll"><table className="cmp-table"><thead><tr>
        <th>{t("Method", "Método")}</th><th>P</th><th>S</th>
      </tr></thead><tbody>{(["M08", "M13"] as const).map(method => <tr key={method}><td>{method}</td>
        {(["P", "S"] as const).map(phase => {
          const sample = scores.picks[phase], time = method === "M08" ? classical.picks[phase] : sample === null ? null : sample / PHASE_RATE_HZ;
          return <td key={phase}>{time === null ? t("No pick", "Sin marca") : `${formatNumber(time, es ? "es-CL" : "en-US", { maximumFractionDigits: 2 })} s`}</td>;
        })}</tr>)}</tbody></table>
        <p className="plot-note">{t("Both methods use the same selected waveform. M08 labels the first two separated energy crossings provisionally as P and S. Analyst picks are not used to select them.",
          "Ambos métodos usan la misma onda seleccionada. M08 asigna provisionalmente P y S a los dos primeros cruces de energía separados. Las marcas de analista no intervienen en su selección.")}</p>
      </div>}
      <p className="plot-note">{t("Arrival selection used all 6,000 raw ONNX output samples before display reduction. Solid markers are accepted model picks; dashed markers are STEAD analyst references, not ground truth. A missing marker is an abstention or a missing reference.",
        "Las llegadas se eligieron con las 6.000 muestras originales de ONNX antes de reducir la visualización. Marcas continuas: predicciones aceptadas; discontinuas: referencias de analista STEAD, no verdad física. Marca ausente: abstención o referencia inexistente.")}</p>
      {record && <p className="plot-note">{t("STEAD analyst reference", "Referencia de analista STEAD")}: P {record.analyst_p_s == null ? t("not recorded", "sin registro") : `${formatNumber(record.analyst_p_s, es ? "es-CL" : "en-US", { maximumFractionDigits: 2 })} s`} · S {record.analyst_s_s == null ? t("not recorded", "sin registro") : `${formatNumber(record.analyst_s_s, es ? "es-CL" : "en-US", { maximumFractionDigits: 2 })} s`}.</p>}
      {trace.analystReference && <p className="plot-note">{t("Supplied analyst reference", "Referencia de analista suministrada")}: {trace.analystReference.source} · P {trace.analystReference.P ?? "n/a"} s · S {trace.analystReference.S ?? "n/a"} s. {t("Relative to window start; not ground truth.", "Relativa al inicio de ventana, no es verdad física.")}</p>}
      {(record || trace.analystReference) && classical && <div className="table-scroll"><table className="cmp-table"><thead><tr>
        <th>{t("Pick minus analyst [s]", "Marca menos analista [s]")}</th><th>P</th><th>S</th>
      </tr></thead><tbody>{(["M08", "M13"] as const).map(method => <tr key={method}><td>{method}</td>
        {(["P", "S"] as const).map(phase => {
          const reference = record ? (phase === "P" ? record.analyst_p_s : record.analyst_s_s) : trace.analystReference?.[phase] ?? null;
          const sample = scores.picks[phase];
          const pick = method === "M08" ? classical.picks[phase] : sample === null ? null : sample / PHASE_RATE_HZ;
          return <td key={phase}>{reference === null || pick === null ? t("Not evaluable", "No evaluable") :
            `${formatNumber(pick - reference, es ? "es-CL" : "en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2, signDisplay: "always" })} s`}</td>;
        })}</tr>)}</tbody></table></div>}
    </>}
    {benchmark && modelSource === "curated" && <div className="phase-benchmark">
      <h3>{t("Offline held-out P/S benchmark", "Benchmark P/S reservado offline")}</h3>
      <p>{t(`All ${formatCount(benchmark.selected, "en-US")} selected STEAD test traces, including ${formatCount(benchmark.qc_rejected, "en-US")} QC rejections counted as unpicked; ${formatCount(benchmark.valid, "en-US")} QC-valid. F1 uses ±0.5 s agreement with manual picks. This is not the 24-trace browser display or a browser accuracy score.`,
        `Las ${formatCount(benchmark.selected, "es-CL")} trazas de prueba STEAD, incluidas ${formatCount(benchmark.qc_rejected, "es-CL")} rechazadas por QC contadas sin marca; ${formatCount(benchmark.valid, "es-CL")} válidas. F1 usa acuerdo ±${formatNumber(0.5, "es-CL")} s con marcas manuales. No es la vista web de 24 ni una cifra de precisión web.`)}</p>
      <div className="table-scroll"><table className="cmp-table"><thead><tr>
        <th>{t("Method", "Método")}</th><th>{t("Phase", "Fase")}</th><th>F1 @ ±0.5 s</th>
        <th>{t("Within tolerance / reference", "Dentro de tolerancia / referencia")}</th>
        <th>{t("Median |timing error|", "Mediana |error temporal|")}</th>
      </tr></thead><tbody>
        {(["M08", "M13"] as const).flatMap(method => (["P", "S"] as const).map(phase => {
          const row = benchmark.nominal[method][phase];
          return <tr key={`${method}-${phase}`}><td>{method}</td><td>{phase}</td>
            <td>{formatNumber(row.f1_at_0p5s, es ? "es-CL" : "en-US", { maximumFractionDigits: 4 })}</td><td>{formatCount(row.correct_within_0p5s, es ? "es-CL" : "en-US")} / {formatCount(row.reference_count, es ? "es-CL" : "en-US")}</td>
            <td>{row.timing_absolute_median_s === null ? t("not available", "no disponible") : `${formatNumber(row.timing_absolute_median_s, es ? "es-CL" : "en-US", { maximumFractionDigits: 2 })} s`}</td></tr>;
        }))}
      </tbody></table></div>
    </div>}
  </section>;
}
