import { useEffect, useRef, useState } from "react";
import { runMtLocal } from "../api/mt-local";
import { Plot } from "./ScientificPlots";
import { MtLocalInversePanel } from "./MtLocalInversePanel";

type Options = Parameters<typeof runMtLocal>[1];
type Tensor = { real: number[][][]; imag: number[][][]; sigma: number[][][]; rotation_deg: number[] };
type Preview = { id: string; frequencies_hz: number[]; tensor: Tensor; provenance: Record<string, unknown> };
type Scores = { xx_component_wrms: number; yy_component_wrms: number; antisymmetry_conservative_wrms: number; threshold: number; passes_screen: boolean };
const MIN_BYTES = 128;
const MAX_BYTES = 5 * 1024 * 1024;
const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

function checkedPreview(value: unknown, hash: string, bytes: number): { preview: Preview; scores: Scores } {
  if (!record(value) || !record(value.tensor) || !record(value.provenance) ||
      value.schema !== "caos/edi-preflight-preview/v1" || value.one_d_inversion_eligible !== false ||
      value.provenance.official_parser_verified !== false || !record(value.compatibility) ||
      value.provenance.source_sha256 !== hash || value.provenance.source_bytes !== bytes ||
      !Array.isArray(value.frequencies_hz) || value.frequencies_hz.length < 2 || value.frequencies_hz.length > 512)
    throw new Error("EDI preview identity or dimensions are invalid.");
  const f = value.frequencies_hz;
  if (!f.every((v, i) => finite(v) && v > 0 && (i === 0 || v > f[i - 1]))) throw new Error("Invalid frequency axis.");
  for (const key of ["real", "imag", "sigma"] as const) {
    const a = value.tensor[key];
    if (!Array.isArray(a) || a.length !== f.length || !a.every(m => Array.isArray(m) && m.length === 2 &&
        m.every(row => Array.isArray(row) && row.length === 2 && row.every(v => finite(v) && (key !== "sigma" || v > 0)))))
      throw new Error("Invalid impedance tensor or uncertainty.");
  }
  const rotation = value.tensor.rotation_deg;
  if (!Array.isArray(rotation) || rotation.length !== f.length || !rotation.every(finite)) throw new Error("Invalid rotation axis.");
  const preview: Preview = { ...value, id: typeof value.id === "string" ? value.id : "", frequencies_hz: f as number[],
    tensor: value.tensor as Tensor, provenance: value.provenance };
  const c = value.compatibility;
  const keys = ["xx_component_wrms", "yy_component_wrms", "antisymmetry_conservative_wrms"] as const;
  const local = screenScores(preview.tensor);
  if (c.threshold !== 3 || typeof c.passes_screen !== "boolean" || c.passes_screen !== local.passes_screen ||
      !keys.every(key => finite(c[key]) && c[key] >= 0 && Math.abs(c[key] - local[key]) <= 1e-10 * Math.max(1, c[key], local[key])))
    throw new Error("Browser scores disagree with canonical EDI compatibility.");
  return { preview, scores: c as Scores };
}

function screenScores(t: Tensor): Scores {
  const n = t.real.length;
  const score = (a: number, b: number, anti = false) => Math.sqrt(t.real.reduce((sum, row, i) => {
    const re = anti ? row[0][1] + row[1][0] : row[a][b];
    const im = anti ? t.imag[i][0][1] + t.imag[i][1][0] : t.imag[i][a][b];
    const sd = anti ? t.sigma[i][0][1] + t.sigma[i][1][0] : t.sigma[i][a][b];
    return sum + (re * re + im * im) / (sd * sd);
  }, 0) / (2 * n));
  const xx = score(0, 0), yy = score(1, 1), anti = score(0, 1, true);
  if (![xx, yy, anti].every(Number.isFinite)) throw new Error("Nonfinite tensor screening score.");
  return { xx_component_wrms: xx, yy_component_wrms: yy, antisymmetry_conservative_wrms: anti,
    threshold: 3, passes_screen: [xx, yy, anti].every(v => v <= 3) };
}

async function digest(bytes: ArrayBuffer) {
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)), b => b.toString(16).padStart(2, "0")).join("");
}

export function MtLocalWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [file, setFile] = useState<File | null>(null);
  const [units, setUnits] = useState<Options["units"] | "">("");
  const [sign, setSign] = useState<Options["sign_convention"] | "">("");
  const [variance, setVariance] = useState<Options["variance_convention"] | "">("");
  const [rotation, setRotation] = useState<Options["rotation"] | "">("");
  const [reference, setReference] = useState<"" | "geographic-north">("");
  const [result, setResult] = useState<{ preview: Preview; scores: Scores; input: Record<string, unknown> } | null>(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState(""), [controls, setControls] = useState(false);
  const [frequency, setFrequency] = useState(0), [curve, setCurve] = useState<"apparent" | "phase">("apparent");
  const epoch = useRef(0);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => { epoch.current++; active.current?.abort(); }, []);
  const reset = () => { epoch.current++; active.current?.abort(); active.current = null; setResult(null); setBusy(false); setError(""); setFrequency(0); };
  const ready = !!file && !!units && !!sign && !!variance && !!rotation && (rotation === "preserve" || !!reference);

  async function run() {
    if (!file || !units || !sign || !variance || !rotation || !ready) return;
    const token = ++epoch.current;
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setBusy(true); setError(""); setResult(null);
    try {
      if (file.size < MIN_BYTES || file.size > MAX_BYTES) throw new Error(t("Choose an EDI file from 128 bytes to 5 MiB.", "Seleccione un archivo EDI de 128 bytes a 5 MiB."));
      const hash = await digest(await file.arrayBuffer());
      if (epoch.current !== token) return;
      const options: Options = { units, sign_convention: sign, variance_convention: variance, rotation,
        rotation_reference: rotation === "geographic" ? "geographic-north" : null };
      const value = await runMtLocal(file, options, controller.signal);
      if (epoch.current !== token) return;
      const { preview, scores } = checkedPreview(value, hash, file.size);
      setResult({ preview, scores, input: { filename: file.name, sha256: hash, bytes: file.size, declarations: options } });
      setFrequency(0); setControls(false);
    } catch (reason) { if (epoch.current === token) setError(reason instanceof Error ? reason.message : String(reason)); }
    finally { if (epoch.current === token) { active.current = null; setBusy(false); } }
  }

  function exportReceipt() {
    if (!result) return;
    const receipt = { schema: "local-m05-preliminary-screen-1", input: result.input, preview: result.preview,
      compatibility: result.scores, official_parser_verified: false, inversion_performed: false,
      one_d_inversion_eligible: false, method_accepted: false };
    const url = URL.createObjectURL(new Blob([JSON.stringify(receipt, null, 2)], { type: "application/json" }));
    const link = document.createElement("a"); link.href = url; link.download = "m05-preliminary-screen.json"; link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  const series = result ? ([0, 1] as const).map(i => ({ name: i === 0 ? "Zxy" : "−Zyx", points: true,
    values: result.preview.frequencies_hz.map((f, k) => {
      const re = result.preview.tensor.real[k][i === 0 ? 0 : 1][i === 0 ? 1 : 0] * (i === 0 ? 1 : -1);
      const im = result.preview.tensor.imag[k][i === 0 ? 0 : 1][i === 0 ? 1 : 0] * (i === 0 ? 1 : -1);
      return curve === "apparent" ? (re * re + im * im) / (4 * Math.PI * 1e-7 * 2 * Math.PI * f) : Math.atan2(im, re) * 180 / Math.PI;
    }) })) : [];
  return <div className="page-body wide workbench processing-workbench">
    <aside className={`instrument-sidebar processing-sidebar ${controls ? "expanded" : ""}`}>
      <button className="btn" onClick={onCurated}>{t("Return to experiments", "Volver a experimentos")}</button>
      <div className="instrument-brand"><span className="small-caps">M05 · EDI</span><h1>{t("Local EDI tensor screen", "Control tensorial EDI local")}</h1></div>
      <button className="btn mobile-controls-toggle" aria-expanded={controls} onClick={() => setControls(v => !v)}>{controls ? t("Close EDI controls", "Cerrar controles EDI") : t("EDI controls", "Controles EDI")}</button>
      <div className="processing-controls">
        <p>{t("Preview a full impedance tensor locally. Declare the source conventions explicitly. EDI size must be 128 bytes to 5 MiB.", "Previsualice un tensor de impedancia completo localmente. Declare las convenciones de origen. El tamaño debe ser de 128 bytes a 5 MiB.")}</p>
        <label className="select-control"><span>{t("EDI sounding file", "Archivo de sondeo EDI")}</span><input type="file" accept=".edi" onChange={e => { reset(); setFile(e.target.files?.[0] ?? null); }} /></label>
        <label className="select-control"><span>{t("Input impedance units", "Unidades de impedancia de entrada")}</span><select value={units} onChange={e => { reset(); setUnits(e.target.value as typeof units); }}><option value="">{t("Select units", "Seleccione unidades")}</option><option value="ohm">E/H · Ω</option><option value="mt">mV/km/nT</option></select></label>
        <label className="select-control"><span>{t("Time sign convention", "Convención de signo temporal")}</span><select value={sign} onChange={e => { reset(); setSign(e.target.value as typeof sign); }}><option value="">{t("Select sign", "Seleccione signo")}</option><option value="+">+iωt</option><option value="-">−iωt</option></select></label>
        <label className="select-control"><span>{t("Variance convention", "Convención de varianza")}</span><select value={variance} onChange={e => { reset(); setVariance(e.target.value as typeof variance); }}><option value="">{t("Select convention", "Seleccione convención")}</option><option value="complex">{t("Complex variance", "Varianza compleja")}</option><option value="per-real-component">{t("Per real component", "Por componente real")}</option></select></label>
        <label className="select-control"><span>{t("Rotation handling", "Tratamiento de rotación")}</span><select value={rotation} onChange={e => { reset(); setRotation(e.target.value as typeof rotation); setReference(""); }}><option value="">{t("Select rotation", "Seleccione rotación")}</option><option value="preserve">{t("Preserve input frame", "Conservar marco de entrada")}</option><option value="geographic">{t("Rotate to geographic axes", "Rotar a ejes geográficos")}</option></select></label>
        {rotation === "geographic" && <label className="select-control"><span>{t("Rotation reference", "Referencia de rotación")}</span><select value={reference} onChange={e => { reset(); setReference(e.target.value as typeof reference); }}><option value="">{t("Select reference", "Seleccione referencia")}</option><option value="geographic-north">{t("Geographic north", "Norte geográfico")}</option></select></label>}
        <button className="btn primary" disabled={!ready || busy} onClick={() => void run()}>{busy ? t("Screening…", "Controlando…") : t("Run preliminary tensor screen", "Ejecutar control tensorial preliminar")}</button>
        {error && <p role="alert">{error}</p>}
        <p className="plot-note">{t("The browser performs a strict preflight only. Official parser verification and server M05 processing remain separate.", "El navegador solo realiza una revisión preliminar estricta. La verificación del lector oficial y el procesamiento M05 del servidor son independientes.")}</p>
      </div>
    </aside>
    <main className="instrument-main processing-main" aria-label={t("EDI screening results", "Resultados del control EDI")}>
      {!result ? <section className="project-note"><h2>{t("Awaiting an EDI sounding", "Esperando un sondeo EDI")}</h2><p>{t("Choose a file and its documented conventions to inspect the preliminary tensor screen.", "Seleccione un archivo y sus convenciones documentadas para inspeccionar el control tensorial preliminar.")}</p></section> : <>
        <header className="processing-status"><strong>{result.scores.passes_screen ? t("Preliminary screen passed", "Control preliminar aprobado") : t("Preliminary screen failed", "Control preliminar rechazado")}</strong><span>{result.preview.id} · {result.preview.frequencies_hz.length} {t("frequency samples", "muestras de frecuencia")}</span></header>
        <section className="project-note"><h2>{t("Necessary isotropic 1D consistency", "Consistencia isotrópica 1D necesaria")}</h2>
          <p>{t("Scores at or below 3 pass the necessary screen. This preview does not verify the official parser, perform an inversion or establish 1D geology.", "Los puntajes de hasta 3 pasan el control necesario. Esta vista no verifica el lector oficial, no realiza inversión ni establece geología 1D.")}</p>
          <dl>{[["Zxx", result.scores.xx_component_wrms], ["Zyy", result.scores.yy_component_wrms], ["Zxy + Zyx", result.scores.antisymmetry_conservative_wrms]].map(([label, score]) => <div key={label}><dt>{label} WRMS</dt><dd>{Number(score).toPrecision(6)}</dd></div>)}</dl>
        </section>
        <section className="project-note"><h2>{t("Observed response", "Respuesta observada")}</h2>
          <label className="select-control"><span>{t("Response view", "Vista de respuesta")}</span><select value={curve} onChange={e => setCurve(e.target.value as typeof curve)}><option value="apparent">{t("Apparent resistivity", "Resistividad aparente")}</option><option value="phase">{t("Phase", "Fase")}</option></select></label>
          <Plot x={result.preview.frequencies_hz} series={series} title={curve === "apparent" ? t("Apparent resistivity", "Resistividad aparente") : t("Impedance phase", "Fase de impedancia")} xLabel={t("Frequency [Hz]", "Frecuencia [Hz]")} yLabel={curve === "apparent" ? "Ω m" : "°"} logX logY={curve === "apparent"} />
        </section>
        <section className="project-note"><h2>{t("Tensor at frequency", "Tensor por frecuencia")}</h2>
          <label className="select-control"><span>{t("Frequency [Hz]", "Frecuencia [Hz]")}</span><select value={frequency} onChange={e => setFrequency(Number(e.target.value))}>{result.preview.frequencies_hz.map((f, i) => <option key={i} value={i}>{f}</option>)}</select></label>
          <p>{t("Rotation", "Rotación")} · {result.preview.tensor.rotation_deg[frequency]}°</p>
          <table><thead><tr><th>{t("Component", "Componente")}</th><th>Re [Ω]</th><th>Im [Ω]</th><th>σ [Ω]</th></tr></thead><tbody>{(["xx", "xy", "yx", "yy"] as const).map((name, i) => <tr key={name}><th>{name}</th>{(["real", "imag", "sigma"] as const).map(key => <td key={key}>{result.preview.tensor[key][frequency][Math.floor(i / 2)][i % 2].toPrecision(6)}</td>)}</tr>)}</tbody></table>
        </section>
        <section className="project-note"><h2>{t("Provenance", "Procedencia")}</h2><p>SHA-256 · <code>{String(result.input.sha256)}</code></p>
          <p>{t("Official parser verification: pending. Inversion performed: no.", "Verificación del lector oficial pendiente. Inversión realizada no.")}</p>
          <details><summary>{t("Parser record", "Registro del lector")}</summary><pre>{JSON.stringify(result.preview.provenance, null, 2)}</pre></details>
          <button className="btn" onClick={exportReceipt}>{t("Export preliminary screen receipt", "Exportar recibo de control preliminar")}</button>
        </section>
        <MtLocalInversePanel es={es} file={file} screenPassed={result.scores.passes_screen}
          options={units && sign && variance && rotation ? { units, sign_convention: sign,
            variance_convention: variance, rotation, rotation_reference: rotation === "geographic" ? "geographic-north" : null } : null} />
      </>}
    </main>
  </div>;
}
