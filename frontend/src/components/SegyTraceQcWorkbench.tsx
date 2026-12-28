import { useEffect, useMemo, useRef, useState } from "react";
import "./SegyTraceQcWorkbench.css";
import { SEGY_MAX_BYTES, segyTraceSamples, segySourceGathers, segyGatherRaster, type SegyDeclaration, type SegyQc } from "../api/segy-trace-qc";
import { prepareSegyFwi, type FwiPreparation } from "../api/segy-fwi-prepare";

// Canvas does not resolve CSS variables itself. Read the shell tokens on each
// draw and redraw when the shell changes its theme.
function useCanvasTheme() {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const observer = new MutationObserver(() => setRevision(n => n + 1));
    observer.observe(document.documentElement, { subtree: true, attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);
  return revision;
}
function usePlotWidth(ref: React.RefObject<HTMLCanvasElement | null>) {
  const [width, setWidth] = useState(760);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const observer = new ResizeObserver(() => {
      const next = Math.round(canvas.getBoundingClientRect().width);
      if (next >= 240) setWidth(next);
    });
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}
function canvasTheme(canvas: HTMLCanvasElement) {
  const style = getComputedStyle(canvas);
  const token = (name: string) => style.getPropertyValue(name).trim();
  return { surface: token("--color-surface"), text: token("--color-fg"),
    subtle: token("--color-fg-subtle"), primary: token("--color-accent"),
    secondary: token("--color-accent-2"), cursor: token("--color-bad"),
    font: `${style.fontSize} ${style.fontFamily}` };
}

function GeometryPlot({ qc, selected, es }: { qc: SegyQc; selected: number; es: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const theme = useCanvasTheme();
  const width = usePlotWidth(ref);
  const height = width < 520 ? 250 : 330;
  useEffect(() => {
    const canvas = ref.current, ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const colors = canvasTheme(canvas);
    let xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity;
    for (const trace of qc.traces) for (const [x, y] of [trace.source_xy_m, trace.receiver_xy_m]) {
      xmin = Math.min(xmin, x); xmax = Math.max(xmax, x); ymin = Math.min(ymin, y); ymax = Math.max(ymax, y);
    }
    const left = 28, bottom = height - 60, right = width - 18;
    const scale = Math.min((right - left) / Math.max(1, xmax - xmin), (bottom - 30) / Math.max(1, ymax - ymin));
    const x = (v: number) => left + (v - xmin) * scale, y = (v: number) => bottom - (v - ymin) * scale;
    ctx.fillStyle = colors.surface; ctx.fillRect(0, 0, width, height); ctx.strokeStyle = colors.subtle; ctx.fillStyle = colors.text;
    ctx.font = colors.font; ctx.beginPath(); ctx.moveTo(left, y(ymax)); ctx.lineTo(left, bottom); ctx.lineTo(x(xmax), bottom); ctx.stroke();
    ctx.fillText(`x [m] ${xmin} to ${xmax}`, left, height - 14, width - left - 8);
    ctx.fillText(`y [m] ${ymin} to ${ymax}`, left, 17, width - left - 8);
    for (const trace of qc.traces) {
      ctx.fillStyle = colors.primary; ctx.fillRect(x(trace.source_xy_m[0]) - 2, y(trace.source_xy_m[1]) - 2, 4, 4);
      ctx.fillStyle = colors.secondary; ctx.fillRect(x(trace.receiver_xy_m[0]) - 2, y(trace.receiver_xy_m[1]) - 2, 4, 4);
    }
    const trace = qc.traces[selected];
    ctx.strokeStyle = colors.text; ctx.lineWidth = 2; ctx.beginPath();
    ctx.moveTo(x(trace.source_xy_m[0]), y(trace.source_xy_m[1])); ctx.lineTo(x(trace.receiver_xy_m[0]), y(trace.receiver_xy_m[1])); ctx.stroke();
    for (const point of [trace.source_xy_m, trace.receiver_xy_m]) {
      ctx.beginPath(); ctx.arc(x(point[0]), y(point[1]), 6, 0, Math.PI * 2); ctx.stroke();
    }
  }, [qc, selected, theme, width, height]);
  return <figure><figcaption>{es ? "Geometría XY · acento fuentes, acento secundario receptores, línea traza seleccionada" : "XY geometry · primary sources, secondary receivers, line selected trace"}</figcaption>
    <canvas ref={ref} width={width} height={height} className="segy-qc-canvas" role="img" aria-label={es ? "Geometría de adquisición XY en metros" : "Acquisition XY geometry in metres"}/></figure>;
}

function TracePlot({ values, interval, sample, onSample, es }: { values: number[]; interval: number; sample: number; onSample: (i: number) => void; es: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const theme = useCanvasTheme();
  const width = usePlotWidth(ref);
  const height = width < 520 ? 250 : 320;
  const bounds = useMemo(() => { let min = 0, max = 0; for (const v of values) { min = Math.min(min, v); max = Math.max(max, v); } return { min, max }; }, [values]);
  useEffect(() => {
    const canvas = ref.current, ctx = canvas?.getContext("2d"); if (!canvas || !ctx) return;
    const colors = canvasTheme(canvas);
    const left = 65, right = width - 12, bottom = height - 54, top = 25;
    const span = bounds.max - bounds.min || 1, y = (v: number) => bottom - (v - bounds.min) / span * (bottom - top);
    ctx.fillStyle = colors.surface; ctx.fillRect(0, 0, width, height); ctx.strokeStyle = colors.subtle; ctx.fillStyle = colors.text; ctx.font = colors.font;
    ctx.beginPath(); ctx.moveTo(left, top); ctx.lineTo(left, bottom); ctx.lineTo(right, bottom); ctx.stroke();
    ctx.fillText(bounds.max.toPrecision(3), 3, top + 10, left - 5); ctx.fillText(bounds.min.toPrecision(3), 3, bottom, left - 5);
    ctx.fillText("0", left, bottom + 19);
    ctx.textAlign = "right"; ctx.fillText(`${((values.length - 1) * interval / 1e6).toPrecision(5)} s`, right, bottom + 19);
    ctx.textAlign = "center"; ctx.fillText("t [s]", (left + right) / 2, height - 9); ctx.textAlign = "left";
    ctx.strokeStyle = colors.primary; ctx.beginPath();
    const columns = Math.min(Math.floor(right - left), values.length);
    if (values.length <= columns) {
      values.forEach((v, i) => { const x = left + i / Math.max(1, values.length - 1) * (right - left);
        if (i === 0) ctx.moveTo(x, y(v)); else ctx.lineTo(x, y(v)); });
    } else for (let col = 0; col < columns; col++) {
      const first = Math.floor(col * values.length / columns), end = Math.floor((col + 1) * values.length / columns);
      let lo = Infinity, hi = -Infinity; for (let i = first; i < end; i++) { lo = Math.min(lo, values[i]); hi = Math.max(hi, values[i]); }
      const x = left + col / Math.max(1, columns - 1) * (right - left); ctx.moveTo(x, y(lo)); ctx.lineTo(x, y(hi));
      if (lo === hi) { ctx.moveTo(x, y(lo)); ctx.lineTo(x + .5, y(hi) + .5); }
    }
    ctx.stroke(); ctx.strokeStyle = colors.cursor; const cursor = left + sample / Math.max(1, values.length - 1) * (right - left);
    ctx.beginPath(); ctx.moveTo(cursor, top); ctx.lineTo(cursor, bottom); ctx.stroke();
  }, [values, interval, sample, bounds, theme, width, height]);
  return <figure><figcaption>{es ? "Traza original · amplitud sin unidad inferida" : "Original trace · amplitude unit not inferred"}</figcaption>
    <canvas ref={ref} width={width} height={height} className="segy-qc-canvas segy-qc-trace" role="img"
      aria-label={es ? "Forma de onda temporal" : "Trace waveform over time"} onPointerMove={e => {
        const rect = e.currentTarget.getBoundingClientRect(), px = (e.clientX - rect.left) / rect.width * width;
        onSample(Math.max(0, Math.min(values.length - 1, Math.round((px - 65) / (width - 12 - 65) * (values.length - 1)))));
      }}/></figure>;
}

function GatherPlot({ buffer, qc, trace, sample, onTrace, onSample, es }: {
  buffer: ArrayBuffer; qc: SegyQc; trace: number; sample: number; onTrace: (n: number) => void; onSample: (n: number) => void; es: boolean;
}) {
  const ref = useRef<HTMLCanvasElement>(null), theme = useCanvasTheme(), width = usePlotWidth(ref);
  const groups = useMemo(() => segySourceGathers(qc), [qc]);
  const byTrace = useMemo(() => {
    const lookup = new Map<number, typeof groups[number]>();
    for (const group of groups) for (const item of group.traces) lookup.set(item.index, group);
    return lookup;
  }, [groups]);
  const selected = byTrace.get(trace)!;
  const position = selected.traces.findIndex(item => item.index === trace);
  const first = Math.floor(position / 256) * 256;
  const visible = useMemo(() => selected.traces.slice(first, first + 256), [selected, first]);
  const raster = useMemo(() => segyGatherRaster(buffer, qc, visible.map(item => item.index)), [buffer, qc, visible]);
  const height = width < 520 ? 330 : 440;
  const left = 66, top = 22, bottom = height - 57, right = width - 15;
  const column = position - first;
  useEffect(() => {
    const canvas = ref.current, ctx = canvas?.getContext("2d"); if (!canvas || !ctx) return;
    const colors = canvasTheme(canvas);
    ctx.fillStyle = colors.surface; ctx.fillRect(0, 0, width, height);
    const scratch = document.createElement("canvas"); scratch.width = raster.columns; scratch.height = raster.rows;
    const paint = scratch.getContext("2d", { willReadFrequently: true })!;
    const rgb = (color: string) => {
      paint.fillStyle = color; paint.fillRect(0, 0, 1, 1);
      return Array.from(paint.getImageData(0, 0, 1, 1).data.slice(0, 3));
    };
    const base = rgb(colors.surface), negative = rgb(colors.secondary), positive = rgb(colors.primary);
    const image = ctx.createImageData(raster.columns, raster.rows);
    for (let i = 0; i < raster.values.length; i++) {
      const v = raster.peak ? raster.values[i] / raster.peak : 0;
      const amount = Math.abs(v), endpoint = v < 0 ? negative : positive;
      for (let c = 0; c < 3; c++) image.data[4 * i + c] = base[c] + (endpoint[c] - base[c]) * amount;
      image.data[4 * i + 3] = 255;
    }
    paint.putImageData(image, 0, 0);
    ctx.imageSmoothingEnabled = false; ctx.drawImage(scratch, left, top, right - left, bottom - top);
    ctx.strokeStyle = colors.text; ctx.lineWidth = 1; ctx.font = colors.font; ctx.fillStyle = colors.text;
    ctx.strokeRect(left, top, right - left, bottom - top);
    const x = left + (column + .5) * (right - left) / raster.columns;
    const y = top + (sample + .5) * (bottom - top) / raster.samples;
    ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, bottom); ctx.moveTo(left, y); ctx.lineTo(right, y); ctx.stroke();
    ctx.fillText("0 s", 4, top + 5, left - 7);
    ctx.fillText(`${((raster.samples - 1) * qc.interval_us / 1e6).toPrecision(4)} s`, 4, bottom, left - 7);
    ctx.textAlign = "center"; ctx.fillText(es ? "Traza en orden de distancia" : "Trace in offset order", (left + right) / 2, height - 13);
    ctx.textAlign = "left";
  }, [raster, sample, column, width, height, theme, qc.interval_us, es]);
  return <figure><figcaption>{es ? "Registro de fuente · amplitud firmada, acento secundario negativo y principal positivo" : "Source gather · signed amplitude, secondary accent negative and primary accent positive"}</figcaption>
    <canvas ref={ref} width={width} height={height} className="segy-qc-canvas" role="img"
      aria-label={es ? "Registro de fuente por tiempo y distancia" : "Source gather by time and offset"}
      onPointerDown={e => {
        const rect = e.currentTarget.getBoundingClientRect();
        const x = (e.clientX - rect.left) / rect.width * width, y = (e.clientY - rect.top) / rect.height * height;
        if (x < left || x >= right || y < top || y >= bottom) return;
        const index = Math.min(raster.columns - 1, Math.floor((x - left) / (right - left) * raster.columns));
        onTrace(visible[index].index);
        onSample(Math.min(raster.samples - 1, Math.floor((y - top) / (bottom - top) * raster.samples)));
      }}/>
    <p className="plot-note">{es ? "Cada columna es una traza medida. Se conserva el pico firmado por intervalo visual; la escala usa el máximo absoluto del intervalo de trazas." : "Each column is a measured trace. Display bins retain the signed peak; the scale uses the maximum absolute amplitude of the trace window."} ±{raster.peak.toPrecision(4)}</p>
    {selected.traces.length > 256 && <nav aria-label={es ? "Ventanas de trazas" : "Trace windows"}>
      <button className="btn" disabled={first === 0} onClick={() => onTrace(selected.traces[first - 256].index)}>{es ? "Anterior" : "Previous"}</button>{" "}
      <span>{first + 1}–{first + visible.length} / {selected.traces.length}</span>{" "}
      <button className="btn" disabled={first + 256 >= selected.traces.length} onClick={() => onTrace(selected.traces[first + 256].index)}>{es ? "Siguiente" : "Next"}</button>
    </nav>}
  </figure>;
}

function FwiPreparationForm({ buffer, qc, es }: { buffer: ArrayBuffer; qc: SegyQc; es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [status, setStatus] = useState(""), [busy, setBusy] = useState(false);
  async function prepare(form: HTMLFormElement) {
    const data = new FormData(form), initial = data.get("initial");
    setStatus(""); setBusy(true);
    try {
      if (!(initial instanceof File) || initial.size !== 96*128*4) throw new Error();
      const p: FwiPreparation = { id: String(data.get("id")), citation: String(data.get("citation")),
        rights: data.get("rights") as FwiPreparation["rights"], scope: data.get("scope") as FwiPreparation["scope"],
        frequency: Number(data.get("frequency")), beta: Number(data.get("beta")), iterations: Number(data.get("iterations")),
        depth: data.get("depth") === "on", amplitude: data.get("amplitude") === "on", wavelet: data.get("wavelet") === "on" };
      const { archive } = await prepareSegyFwi(buffer, qc, await initial.arrayBuffer(), p);
      const url = URL.createObjectURL(new Blob([new Uint8Array(archive)], { type: "application/zip" }));
      const a = document.createElement("a"); a.href = url; a.download = `${p.id}-fwi-input.zip`; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
      setStatus(t("Input archive prepared. Run inversion with the local GPU workflow.", "Archivo de entrada preparado. Ejecute la inversión con el flujo GPU local."));
    } catch {
      setStatus(t("Preparation refused. Check canonical geometry, calibration, starting model and declarations.", "Preparación rechazada. Revise geometría, calibración, modelo inicial y declaraciones."));
    } finally { setBusy(false); }
  }
  return <details className="project-note"><summary>{t("Prepare canonical acoustic input", "Preparar entrada acústica canónica")}</summary>
    <p>{t("Requires three sources at x=300, 800, 1275 m, 20 or 40 canonical receivers, 500 µs sampling and IEEE float32. Supply an independent 96 × 128 little-endian velocity grid in m/s. Preparation does not run FWI or upload files.", "Requiere tres fuentes en x=300, 800, 1275 m, 20 o 40 receptores canónicos, muestreo de 500 µs e IEEE float32. Suministre una malla independiente de velocidad 96 × 128 little-endian en m/s. No ejecuta FWI ni carga archivos.")}</p>
    <form className="processing-controls" onSubmit={e => { e.preventDefault(); void prepare(e.currentTarget); }}>
      <label>{t("Case ID", "ID del caso")}<input name="id" required pattern="[A-Za-z0-9_-]{1,64}" maxLength={64}/></label>
      <label>{t("Source citation", "Cita de la fuente")}<input name="citation" required maxLength={2048}/></label>
      <label>{t("Rights", "Derechos")}<select name="rights" aria-label={t("Rights", "Derechos")}><option>owner-permitted</option><option>CC0</option><option>CC-BY</option></select></label>
      <label>{t("Source scope", "Alcance de fuente")}<select name="scope" aria-label={t("Source scope", "Alcance de fuente")}><option>owner-provided</option><option>synthetic-control</option></select></label>
      <label>{t("Initial velocity file [float32-le, m/s]", "Archivo de velocidad inicial [float32-le, m/s]")}<input name="initial" type="file" required/></label>
      {([ ["frequency",t("Frequency [Hz]", "Frecuencia [Hz]"),4,12,"any",8], ["beta",t("Regularization beta", "Regularización beta"),.0001,.1,"any",.01],
        ["iterations",t("Iterations per stage", "Iteraciones por etapa"),1,100,"1",1] ] as const).map(([name,label,min,max,step,value]) =>
        <label key={name}>{label}<input name={name} type="number" min={min} max={max} step={step} defaultValue={value} required/></label>)}
      {([ ["depth",t("Source and receiver depths are 75 m", "Fuentes y receptores están a 75 m de profundidad")],
        ["amplitude",t("Amplitudes match Deepwave scalar point sources", "Las amplitudes corresponden a fuentes escalares puntuales Deepwave")],
        ["wavelet",t("Source wavelet is Ricker with peak at 1.5/f", "La ondícula es Ricker con pico en 1,5/f")] ] as const).map(([name,label]) =>
        <label key={name}><input type="checkbox" name={name} required/> {label}</label>)}
      <button className="btn" disabled={busy}>{t("Prepare input ZIP", "Preparar ZIP de entrada")}</button>
    </form>{status && <p role="status">{status}</p>}
  </details>;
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
      <GatherPlot buffer={result.buffer} qc={result.qc} trace={trace} sample={sample} onTrace={setTrace} onSample={setSample} es={es}/>
      <TracePlot values={values} interval={result.qc.interval_us} sample={sample} onSample={setSample} es={es}/>
      <label>{t("Sample index", "Índice de muestra")} <input type="range" min={0} max={values.length - 1} step={1} value={sample} onChange={e => setSample(Number(e.target.value))}/></label>
      <output role="status">{t("Sample", "Muestra")} {sample} · t={sample * result.qc.interval_us / 1e6} s · {t("amplitude", "amplitud")} {values[sample]}</output>
      <p>{t("QC only. Amplitude units, shot timing and geology are not inferred. This result is not inversion eligible.", "Solo control de calidad. No se infieren unidades de amplitud, tiempos de disparo ni geología. El resultado no es elegible para inversión.")}</p>
      <FwiPreparationForm buffer={result.buffer} qc={result.qc} es={es}/>
    </>}
  </section></div>;
}
