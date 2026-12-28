import { useEffect, useMemo, useRef, useState } from "react";
import { SEGY_MAX_BYTES, segyTraceSamples, type SegyDeclaration, type SegyQc } from "../api/segy-trace-qc";

function GeometryPlot({ qc, selected, es }: { qc: SegyQc; selected: number; es: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current, ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    let xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity;
    for (const trace of qc.traces) for (const [x, y] of [trace.source_xy_m, trace.receiver_xy_m]) {
      xmin = Math.min(xmin, x); xmax = Math.max(xmax, x); ymin = Math.min(ymin, y); ymax = Math.max(ymax, y);
    }
    const scale = Math.min(620 / Math.max(1, xmax - xmin), 230 / Math.max(1, ymax - ymin));
    const x = (v: number) => 75 + (v - xmin) * scale, y = (v: number) => 265 - (v - ymin) * scale;
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, 760, 330); ctx.strokeStyle = "#333"; ctx.fillStyle = "#222";
    ctx.font = "13px sans-serif"; ctx.beginPath(); ctx.moveTo(75, y(ymax)); ctx.lineTo(75, 265); ctx.lineTo(x(xmax), 265); ctx.stroke();
    ctx.fillText(`x [m]  ${xmin} to ${xmax}`, 295, 312); ctx.fillText(`y [m]  ${ymin} to ${ymax}`, 80, 17);
    for (const trace of qc.traces) {
      ctx.fillStyle = "#1663a3"; ctx.fillRect(x(trace.source_xy_m[0]) - 2, y(trace.source_xy_m[1]) - 2, 4, 4);
      ctx.fillStyle = "#ae4823"; ctx.fillRect(x(trace.receiver_xy_m[0]) - 2, y(trace.receiver_xy_m[1]) - 2, 4, 4);
    }
    const trace = qc.traces[selected];
    ctx.strokeStyle = "#111"; ctx.lineWidth = 2; ctx.beginPath();
    ctx.moveTo(x(trace.source_xy_m[0]), y(trace.source_xy_m[1])); ctx.lineTo(x(trace.receiver_xy_m[0]), y(trace.receiver_xy_m[1])); ctx.stroke();
    for (const point of [trace.source_xy_m, trace.receiver_xy_m]) {
      ctx.beginPath(); ctx.arc(x(point[0]), y(point[1]), 6, 0, Math.PI * 2); ctx.stroke();
    }
  }, [qc, selected]);
  return <figure><figcaption>{es ? "Geometría XY · azul fuentes, naranja receptores, línea traza seleccionada" : "XY geometry · blue sources, orange receivers, line selected trace"}</figcaption>
    <canvas ref={ref} width={760} height={330} style={{ width: "100%", height: "auto" }} role="img" aria-label={es ? "Geometría de adquisición XY en metros" : "Acquisition XY geometry in metres"}/></figure>;
}

function TracePlot({ values, interval, sample, onSample, es }: { values: number[]; interval: number; sample: number; onSample: (i: number) => void; es: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const bounds = useMemo(() => { let min = 0, max = 0; for (const v of values) { min = Math.min(min, v); max = Math.max(max, v); } return { min, max }; }, [values]);
  useEffect(() => {
    const ctx = ref.current?.getContext("2d"); if (!ctx) return;
    const span = bounds.max - bounds.min || 1, y = (v: number) => 260 - (v - bounds.min) / span * 225;
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, 760, 320); ctx.strokeStyle = "#333"; ctx.fillStyle = "#222"; ctx.font = "13px sans-serif";
    ctx.beginPath(); ctx.moveTo(75, 25); ctx.lineTo(75, 260); ctx.lineTo(710, 260); ctx.stroke();
    ctx.fillText(String(bounds.max), 3, 35); ctx.fillText(String(bounds.min), 3, 260);
    ctx.fillText("0", 75, 281); ctx.fillText(`${((values.length - 1) * interval / 1e6).toPrecision(5)} s`, 640, 281);
    ctx.fillText("t [s]", 360, 308);
    ctx.strokeStyle = "#1663a3"; ctx.beginPath();
    const columns = Math.min(635, values.length);
    if (values.length <= 635) {
      values.forEach((v, i) => { const x = 75 + i / Math.max(1, values.length - 1) * 635;
        if (i === 0) ctx.moveTo(x, y(v)); else ctx.lineTo(x, y(v)); });
    } else for (let col = 0; col < columns; col++) {
      const first = Math.floor(col * values.length / columns), end = Math.floor((col + 1) * values.length / columns);
      let lo = Infinity, hi = -Infinity; for (let i = first; i < end; i++) { lo = Math.min(lo, values[i]); hi = Math.max(hi, values[i]); }
      const x = 75 + col / Math.max(1, columns - 1) * 635; ctx.moveTo(x, y(lo)); ctx.lineTo(x, y(hi));
      if (lo === hi) { ctx.moveTo(x, y(lo)); ctx.lineTo(x + .5, y(hi) + .5); }
    }
    ctx.stroke(); ctx.strokeStyle = "#b22932"; const cursor = 75 + sample / Math.max(1, values.length - 1) * 635;
    ctx.beginPath(); ctx.moveTo(cursor, 25); ctx.lineTo(cursor, 260); ctx.stroke();
  }, [values, interval, sample, bounds]);
  return <figure><figcaption>{es ? "Traza original · amplitud sin unidad inferida" : "Original trace · amplitude unit not inferred"}</figcaption>
    <canvas ref={ref} width={760} height={320} style={{ width: "100%", height: "auto", cursor: "crosshair" }} role="img"
      aria-label={es ? "Forma de onda temporal" : "Trace waveform over time"} onPointerMove={e => {
        const rect = e.currentTarget.getBoundingClientRect(), px = (e.clientX - rect.left) / rect.width * 760;
        onSample(Math.max(0, Math.min(values.length - 1, Math.round((px - 75) / 635 * (values.length - 1)))));
      }}/></figure>;
}

export function SegyTraceQcWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const worker = useRef<Worker | null>(null);
  const [file, setFile] = useState<File | null>(null), [result, setResult] = useState<{ qc: SegyQc; buffer: ArrayBuffer } | null>(null);
  const [trace, setTrace] = useState(0), [sample, setSample] = useState(0), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const [controls, setControls] = useState(false);
  useEffect(() => () => worker.current?.terminate(), []);
  function reset() { worker.current?.terminate(); worker.current = null; setBusy(false); setResult(null); setError(""); setTrace(0); setSample(0); }
  const values = useMemo(() => result ? segyTraceSamples(result.buffer, result.qc, trace) : [], [result, trace]);
  function inspect(form: HTMLFormElement) {
    reset(); const data = new FormData(form);
    const declaration: SegyDeclaration = { sha256: String(data.get("sha256") ?? "").trim(), sources: Number(data.get("sources")), receivers: Number(data.get("receivers")),
      intervalUs: Number(data.get("intervalUs")), samples: Number(data.get("samples")), scalar: Number(data.get("scalar")) };
    if (!file || file.size <= 3600 || file.size > SEGY_MAX_BYTES || !/^[0-9a-f]{64}$/.test(declaration.sha256) ||
        ![declaration.sources, declaration.receivers, declaration.intervalUs, declaration.samples].every(n => Number.isSafeInteger(n) && n > 0) ||
        !Number.isSafeInteger(declaration.scalar) || declaration.scalar === 0 || Math.abs(declaration.scalar) > 32767) {
      setError(t("Check the file, SHA-256 and declared dimensions/scalar.", "Revise el archivo, SHA-256 y las dimensiones y factor declarados.")); return;
    }
    setBusy(true);
    const next = new Worker(new URL("../workers/segy-trace-qc.worker.ts", import.meta.url), { type: "module" }); worker.current = next;
    const failed = () => { if (worker.current !== next) return; next.terminate(); worker.current = null; setBusy(false);
      setError(t("SEG-Y rejected: check the exact hash, declarations and supported format.", "SEG-Y rechazado: revise el hash, las declaraciones y el formato admitido.")); };
    next.onerror = failed;
    next.onmessage = (event: MessageEvent<{ ok: boolean; qc: SegyQc; buffer: ArrayBuffer }>) => {
      if (worker.current !== next) return;
      if (!event.data.ok) { failed(); return; }
      setResult({ qc: event.data.qc, buffer: event.data.buffer }); setBusy(false); next.terminate(); worker.current = null;
    };
    next.postMessage({ file, declaration });
  }
  const selected = result?.qc.traces[trace];
  return <div className="page-body wide workbench processing-workbench"><aside className={`instrument-sidebar processing-sidebar ${controls ? "expanded" : ""}`}>
    <div className="instrument-brand"><h1>{t("Local SEG-Y trace QC", "Control local de trazas SEG-Y")}</h1></div>
    <button className="btn" onClick={onCurated}>{t("Curated cases", "Casos curados")}</button>
    <button className="btn mobile-controls-toggle" aria-expanded={controls} onClick={() => setControls(!controls)}>{t("SEG-Y controls", "Controles SEG-Y")}</button>
    <form className="processing-controls" onChange={reset} onSubmit={e => { e.preventDefault(); inspect(e.currentTarget); }}>
      <label>{t("Local SEG-Y file", "Archivo SEG-Y local")}<input type="file" accept=".sgy,.segy" required onChange={e => setFile(e.target.files?.[0] ?? null)}/></label>
      <label>SHA-256<input name="sha256" required minLength={64} maxLength={64} pattern="[0-9a-f]{64}" autoComplete="off"/></label>
      {([ ["sources", t("Unique sources", "Fuentes únicas")], ["receivers", t("Unique receivers", "Receptores únicos")],
        ["intervalUs", t("Sample interval [µs]", "Intervalo [µs]")], ["samples", t("Samples per trace", "Muestras por traza")],
        ["scalar", t("Coordinate scalar", "Factor de coordenadas")] ] as const).map(([name, label]) =>
        <label key={name}>{label}<input name={name} type="number" step="1" required/></label>)}
      <button className="btn" disabled={busy} type="submit">{t("Verify and inspect", "Verificar e inspeccionar")}</button>
      {busy && <p role="status">{t("Verifying original bytes and traces", "Verificando bytes y trazas originales")}</p>}
      {error && <p role="alert">{error}</p>}
    </form>
    <p className="plot-note">{t("Local only. No upload. Rev1 big-endian fixed-length traces, no extended headers, metre coordinates, formats 2, 3, 5 and 8. IBM float and other revisions are unsupported.", "Solo local. Sin carga. Rev1 big-endian de longitud fija, sin encabezados extendidos, coordenadas en metros, formatos 2, 3, 5 y 8. IBM float y otras revisiones no se admiten.")}</p>
  </aside><section className="instrument-main processing-main" aria-label={t("SEG-Y inspection", "Inspección SEG-Y")}>
    {!result || !selected ? <p>{t("Supply the original file and its independently declared identity and geometry.", "Suministre el archivo original y su identidad y geometría declaradas independientemente.")}</p> : <>
      <h2>{t("Verified trace inventory", "Inventario de trazas verificado")}</h2>
      <p>{result.qc.trace_count} {t("traces", "trazas")} · {result.qc.samples_per_trace} {t("samples", "muestras")} · {result.qc.interval_us} µs · {t("format", "formato")} {result.qc.sample_format_code}</p>
      <p>SHA-256 <code>{result.qc.source_sha256}</code> · {t("scalar", "factor")} {result.qc.coordinate_scalar}</p>
      <label>{t("Trace index (zero-based)", "Índice de traza (desde cero)")} <input type="number" min={0} max={result.qc.trace_count - 1} step={1} value={trace} onChange={e => {
        const n = e.target.valueAsNumber; if (Number.isInteger(n) && n >= 0 && n < result.qc.trace_count) { setTrace(n); setSample(0); }
      }}/></label>
      <p>{t("Field record", "Registro de campo")} {selected.field_record} · {t("Trace in record", "Traza en registro")} {selected.trace_in_record} · S ({selected.source_xy_m.join(", ")}) m · R ({selected.receiver_xy_m.join(", ")}) m</p>
      <p>{t("Minimum / maximum / RMS", "Mínimo / máximo / RMS")}: {selected.minimum} / {selected.maximum} / {selected.rms}</p>
      <GeometryPlot qc={result.qc} selected={trace} es={es}/>
      <TracePlot values={values} interval={result.qc.interval_us} sample={sample} onSample={setSample} es={es}/>
      <label>{t("Sample index", "Índice de muestra")} <input type="range" min={0} max={values.length - 1} step={1} value={sample} onChange={e => setSample(Number(e.target.value))}/></label>
      <output role="status">{t("Sample", "Muestra")} {sample} · t={sample * result.qc.interval_us / 1e6} s · {t("amplitude", "amplitud")} {values[sample]}</output>
      <p>{t("QC only. Amplitude units, shot timing and geology are not inferred. This result is not inversion eligible.", "Solo control de calidad. No se infieren unidades de amplitud, tiempos de disparo ni geología. El resultado no es elegible para inversión.")}</p>
    </>}
  </section></div>;
}
