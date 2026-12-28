import { useEffect, useRef, useState } from "react";
import { runMtLocalInverse, type MtLocalInverseParameters } from "../api/mt-local-inverse";
import type { MtLocalOptions } from "../api/mt-local";
import { formatNumber } from "../lib/number-format";
import { Plot } from "./ScientificPlots";

type RecordValue = Record<string, unknown>;
const record = (v: unknown): v is RecordValue => !!v && typeof v === "object" && !Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const vector = (v: unknown, n: number): v is number[] =>
  Array.isArray(v) && v.length === n && v.every(finite);

const nonnegative = (v: unknown): v is number => finite(v) && v >= 0;

function comparison(v: unknown, layers: number) {
  if (!record(v) || !vector(v.initial_ohm_m, layers) || !vector(v.model_ohm_m, layers) ||
      v.initial_ohm_m.some(n => n <= 0) || v.model_ohm_m.some(n => n < 1 || n > 6000) ||
      !nonnegative(v.training_objective) || !nonnegative(v.training_component_wrms) ||
      !nonnegative(v.heldout_component_wrms) || typeof v.solver_success !== "boolean" ||
      typeof v.stop_reason !== "string") throw new Error("Invalid inverse comparison.");
  return { initial: v.initial_ohm_m, model: v.model_ohm_m, objective: v.training_objective,
    training: v.training_component_wrms, heldout: v.heldout_component_wrms,
    success: v.solver_success, stopReason: v.stop_reason };
}

type Controls = {
  layers: "1" | "2"; thickness: string; first: string; second: string;
  beta: string; samples: string; seed: string;
};

export function mtInverseParameters(c: Controls): MtLocalInverseParameters {
  const number = (s: string) => s.trim() ? Number(s) : NaN;
  const thickness = c.layers === "2" ? [number(c.thickness)] : [];
  const initial = [number(c.first), ...(c.layers === "2" ? [number(c.second)] : [])];
  const beta = number(c.beta), samples = number(c.samples), seed = number(c.seed);
  if (!["1", "2"].includes(c.layers) || thickness.some(v => !finite(v) || v < 2 || v > 4000) ||
      initial.some(v => !finite(v) || v <= 1 || v >= 6000) || !finite(beta) || beta < 0 || beta > 1 ||
      !Number.isInteger(samples) || samples < 20 || samples > 40 ||
      !Number.isInteger(seed) || seed < 0 || seed > 2147483647)
    throw new Error("Invalid inverse parameters.");
  return { thickness_m: thickness, initial_ohm_m: initial, beta, bootstrap_samples: samples, seed };
}

export async function hashSelectedEdi(file: File, signal: AbortSignal): Promise<string> {
  if (file.size < 128 || file.size > 5 * 1024 * 1024) throw new Error("Invalid EDI size.");
  signal.throwIfAborted();
  const bytes = await file.arrayBuffer();
  signal.throwIfAborted();
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  signal.throwIfAborted();
  return Array.from(new Uint8Array(digest), v => v.toString(16).padStart(2, "0")).join("");
}

/** Validate the display fields and bind the result to the selected bytes and parameters. */
export function mtInverseDisplay(value: unknown, params: MtLocalInverseParameters, expectedHash: string) {
  const invalid = (): never => { throw new Error("Invalid preliminary inverse result."); };
  if (!record(value) || value.schema !== "caos/edi-preliminary-inverse/v1" ||
      value.official_parser_verified !== false || value.truth !== null ||
      !record(value.screen) || !record(value.inverse) || !record(value.evaluation_protocol) ||
      !record(value.parameters) || !record(value.browser_execution)) return invalid();
  const p = value.parameters;
  const sameVector = (v: unknown, expected: number[]) =>
    vector(v, expected.length) && v.every((n, i) => n === expected[i]);
  if (!sameVector(p.thickness_m, params.thickness_m) || !sameVector(p.initial_ohm_m, params.initial_ohm_m) ||
      p.beta !== params.beta || p.bootstrap_samples !== params.bootstrap_samples || p.seed !== params.seed ||
      value.browser_execution.original_sha256 !== expectedHash) return invalid();
  const screen = value.screen, inverse = value.inverse, protocol = value.evaluation_protocol;
  if (!record(screen.provenance) || screen.provenance.official_parser_verified !== false ||
      !/^[a-f0-9]{64}$/.test(expectedHash) || screen.provenance.source_sha256 !== expectedHash ||
      !record(screen.compatibility) || screen.compatibility.passes_screen !== true ||
      !Array.isArray(screen.frequencies_hz)) return invalid();
  const f = screen.frequencies_hz;
  if (f.length < 12 || f.length > 64 || !f.every((v, i) => finite(v) && v > 0 && (!i || v > f[i-1])))
    return invalid();
  if (!record(screen.observed) || !record(screen.observed.xy) || !record(inverse.predicted) ||
      !record(inverse.metrics) || !record(inverse.solver) || !record(inverse.identifiability) ||
      !record(inverse.uncertainty)) return invalid();
  const observed = screen.observed.xy, predicted = inverse.predicted;
  if (!vector(observed.apparent, f.length) || !vector(observed.phase, f.length) ||
      !vector(predicted.apparent, f.length) || !vector(predicted.phase, f.length) ||
      observed.apparent.some(v => v <= 0) || predicted.apparent.some(v => v <= 0) ||
      !vector(inverse.model, params.initial_ohm_m.length) ||
      inverse.model.some(v => v < 1 || v > 6000) ||
      !finite(inverse.metrics.active_component_wrms) || !finite(inverse.metrics.withheld_component_wrms) ||
      typeof inverse.solver.success !== "boolean" || typeof inverse.solver.stop_reason !== "string" ||
      typeof inverse.identifiability.status !== "string" || typeof inverse.uncertainty.status !== "string" ||
      !Array.isArray(protocol.training_mask) || protocol.training_mask.length !== f.length ||
      !protocol.training_mask.every((v, i) => v === (i % 5 !== 4))) return invalid();
  const u = inverse.uncertainty;
  const other = protocol.other_component_check;
  if (!record(other) || other.component !== "sign-corrected Zyx" || other.used_for_selection !== false ||
      !finite(other.training_wrms) || other.training_wrms < 0 ||
      !finite(other.withheld_wrms) || other.withheld_wrms < 0 ||
      !vector(other.real_residual_sigma, f.length) || !vector(other.imag_residual_sigma, f.length)) return invalid();
  const alternateBeta = params.beta === 0 ? 0.01 : params.beta <= 0.1 ? params.beta * 10 : params.beta / 10;
  const beta = protocol.beta_sensitivity, thickness = protocol.thickness_sensitivity;
  if (protocol.component !== "xy" || !record(beta) || beta.beta !== alternateBeta ||
      !Array.isArray(thickness) || thickness.length !== (params.thickness_m.length ? 2 : 0)) return invalid();
  const baseline = comparison(protocol.halfspace_baseline, 1);
  const betaComparison = comparison(beta, params.initial_ohm_m.length);
  const thicknessComparisons = thickness.map((entry, i) => {
    const expected = params.thickness_m.map(h => h * (i === 0 ? 0.8 : 1.2));
    if (!record(entry) || !sameVector(entry.thickness_m, expected)) return invalid();
    return { thickness: expected, ...comparison(entry, params.initial_ohm_m.length) };
  });
  const validCount = (v: unknown): v is number => finite(v) && Number.isInteger(v) && v >= 0;
  if (!["computed", "incomplete"].includes(String(u.status)) ||
      !validCount(u.requested) || u.requested !== params.bootstrap_samples ||
      !validCount(u.completed) || u.completed > u.requested ||
      !finite(u.confidence) || u.confidence <= 0 || u.confidence >= 1) return invalid();
  const n = params.initial_ohm_m.length;
  const hasInterval = vector(u.lower, n) && vector(u.upper, n);
  if (hasInterval && (u.lower as number[]).some((v, i) => v < 1 || v > (u.upper as number[])[i] ||
      (u.upper as number[])[i] > 6000)) return invalid();
  if (!hasInterval && (!Array.isArray(u.lower) || u.lower.length !== 0 ||
      !Array.isArray(u.upper) || u.upper.length !== 0)) return invalid();
  if (u.status === "computed" && (!hasInterval || u.completed !== u.requested)) return invalid();
  const parameters = { ...params, thickness_m: [...params.thickness_m], initial_ohm_m: [...params.initial_ohm_m] };
  return {
    raw: value, parameters, frequencies: f as number[], model: inverse.model,
    observed: { apparent: observed.apparent, phase: observed.phase },
    predicted: { apparent: predicted.apparent, phase: predicted.phase },
    training: protocol.training_mask as boolean[], activeWrms: inverse.metrics.active_component_wrms,
    withheldWrms: inverse.metrics.withheld_component_wrms, success: inverse.solver.success,
    stopReason: inverse.solver.stop_reason, identifiability: inverse.identifiability.status,
    uncertainty: String(u.status), sha256: expectedHash,
    otherComponent: { training: other.training_wrms, withheld: other.withheld_wrms,
      realResidual: other.real_residual_sigma, imagResidual: other.imag_residual_sigma },
    comparisons: { baseline, beta: { value: alternateBeta, ...betaComparison }, thickness: thicknessComparisons },
    bootstrap: { requested: u.requested, completed: u.completed, confidence: u.confidence,
      interval: hasInterval ? { lower: u.lower as number[], upper: u.upper as number[] } : null },
  };
}

/** Compare only scores from the same frequency partition. Zyx never selects the fit. */
export function MtInverseEvaluation({ result, es }: { result: ReturnType<typeof mtInverseDisplay>; es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const fmt = (n: number) => formatNumber(n, es ? "es-CL" : "en-US", { maximumFractionDigits: 5 });
  const { baseline, beta, thickness } = result.comparisons;
  const rows = [
    { label: t("Selected Zxy fit", "Ajuste Zxy seleccionado"), training: result.activeWrms,
      heldout: result.withheldWrms, success: result.success, stopReason: result.stopReason, model: result.model },
    { label: t("Halfspace control", "Control de semiespacio"), ...baseline },
    { label: `β = ${fmt(beta.value)}`, ...beta },
    ...thickness.map(v => ({ label: `h = ${v.thickness.map(fmt).join(" / ")} m`, ...v })),
  ];
  const scoreRows = [
    { component: "Zxy", training: result.activeWrms, heldout: result.withheldWrms,
      role: t("Fitted component", "Componente ajustado") },
    { component: "Zyx", training: result.otherComponent.training, heldout: result.otherComponent.withheld,
      role: t("Sign-corrected independent check", "Control independiente con signo corregido") },
  ];
  const maxHeldout = Math.max(...scoreRows.map(v => v.heldout));
  const maxControlHeldout = Math.max(...rows.map(v => v.heldout));
  const bar = (value: number, maximum: number) => <span aria-hidden="true" style={{ display: "inline-block", width: "6rem" }}>
    <span style={{ display: "block", height: "0.5rem", background: "currentColor",
      width: `${maximum ? 100 * value / maximum : 0}%` }}/></span>;
  return <section aria-label={t("Evaluation and sensitivity", "Evaluación y sensibilidad")}>
    <h3>{t("Baseline and sensitivity", "Control y sensibilidad")}</h3>
    <p>{t("Each control refits Zxy on the same training frequencies. β and thickness controls change one setting at a time. Compare heldout WRMS, not objectives across different settings.",
      "Cada control reajusta Zxy en las mismas frecuencias de entrenamiento. Los controles de β y espesor cambian una opción a la vez. Compare el WRMS reservado, no los objetivos entre configuraciones distintas.")}</p>
    <p>{t("Heldout bars share the maximum WRMS in this table.", "Las barras de reserva comparten el WRMS máximo de esta tabla.")}</p>
    <table><thead><tr><th>{t("Run", "Ejecución")}</th><th>ρ [Ω m]</th>
      <th>{t("Training WRMS", "WRMS entrenamiento")}</th><th>{t("Heldout WRMS", "WRMS reserva")}</th>
      <th>{t("Solver / stop", "Solver / parada")}</th></tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}><th scope="row">{r.label}</th>
        <td>{r.model.map(fmt).join(" / ")}</td><td>{fmt(r.training)}</td><td>{fmt(r.heldout)} {bar(r.heldout, maxControlHeldout)}</td>
        <td>{r.success ? t("Converged", "Convergió") : t("Failed", "Falló")} · {r.stopReason}</td></tr>)}</tbody>
    </table>
    {!thickness.length && <p>{t("Thickness sensitivity is unavailable for a halfspace.",
      "La sensibilidad al espesor no aplica al semiespacio.")}</p>}
    <h3>{t("Component checks", "Controles por componente")}</h3>
    <p>{t("Zyx is excluded from fitting and selection. Bars show heldout component WRMS on a common scale; lower is closer to the observations. Both components use the same frequency partition.",
      "Zyx se excluye del ajuste y de la selección. Las barras muestran el WRMS reservado por componente en una escala común. Un valor menor indica mayor cercanía a las observaciones. Ambos componentes usan la misma partición de frecuencias.")}</p>
    <table><thead><tr><th>{t("Component", "Componente")}</th><th>{t("Training WRMS", "WRMS entrenamiento")}</th>
      <th>{t("Heldout WRMS", "WRMS reserva")}</th></tr></thead><tbody>
      {scoreRows.map(r => <tr key={r.component}><th scope="row">{r.component} · {r.role}</th><td>{fmt(r.training)}</td>
        <td>{fmt(r.heldout)} {bar(r.heldout, maxHeldout)}</td></tr>)}
    </tbody></table>
  </section>;
}

export function MtLocalInversePanel({ es, file, options, screenPassed }: {
  es: boolean; file: File | null; options: MtLocalOptions | null; screenPassed: boolean;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const fmt = (n: number) => formatNumber(n, es ? "es-CL" : "en-US", { maximumFractionDigits: 5 });
  const [controls, setControls] = useState<Controls>({
    layers: "2", thickness: "350", first: "120", second: "12", beta: "0.05", samples: "20", seed: "61001",
  });
  const [result, setResult] = useState<ReturnType<typeof mtInverseDisplay> | null>(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  const [curve, setCurve] = useState<"apparent" | "phase">("apparent");
  const [selected, setSelected] = useState(0);
  const active = useRef<AbortController | null>(null), generation = useRef(0);
  const optionsKey = JSON.stringify(options);
  useEffect(() => {
    generation.current++;
    active.current?.abort(); active.current = null;
    setResult(null); setBusy(false); setError(""); setSelected(0);
    return () => { generation.current++; active.current?.abort(); };
  }, [file, optionsKey, screenPassed]);

  function cancel() {
    generation.current++; active.current?.abort(); active.current = null; setBusy(false);
  }
  function change(key: keyof Controls, value: string) {
    setControls(old => ({ ...old, [key]: value }));
    setResult(null); setError(""); setSelected(0);
  }
  async function run() {
    if (!file || !options || !screenPassed || busy) return;
    let parameters: MtLocalInverseParameters;
    try { parameters = mtInverseParameters(controls); }
    catch { setError(t("Check the layer, resistivity, beta, sample count and seed bounds.",
      "Revise los límites de capas, resistividad, beta, muestras y semilla.")); return; }
    active.current?.abort();
    const controller = new AbortController(), token = ++generation.current;
    active.current = controller; setBusy(true); setError(""); setResult(null); setSelected(0);
    try {
      const expectedHash = await hashSelectedEdi(file, controller.signal);
      if (token !== generation.current) return;
      const raw = await runMtLocalInverse(file, options, parameters, controller.signal);
      if (token === generation.current) setResult(mtInverseDisplay(raw, parameters, expectedHash));
    } catch (e) {
      if (token === generation.current && !controller.signal.aborted)
        setError(e instanceof Error ? e.message : t("Inverse failed.", "Falló la inversión."));
    } finally {
      if (token === generation.current) { setBusy(false); active.current = null; }
    }
  }
  function download() {
    if (!result) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify({ ...result.raw, parameters: result.parameters }, null, 2)], { type: "application/json" }));
    const a = document.createElement("a"); a.href = url; a.download = "edi-preliminary-inverse.json"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  const fields: [keyof Controls, string, string][] = [
    ...(controls.layers === "2" ? [["thickness", t("Fixed first-layer thickness [m]", "Espesor fijo de primera capa [m]"), "2–4000"] as [keyof Controls, string, string]] : []),
    ["first", t("Initial resistivity, layer 1 [Ω m]", "Resistividad inicial, capa 1 [Ω m]"), "1–6000"],
    ...(controls.layers === "2" ? [["second", t("Initial resistivity, layer 2 [Ω m]", "Resistividad inicial, capa 2 [Ω m]"), "1–6000"] as [keyof Controls, string, string]] : []),
    ["beta", "β", "0–1"], ["samples", t("Bootstrap samples", "Muestras bootstrap"), "20–40"],
    ["seed", t("Random seed", "Semilla aleatoria"), "0–2147483647"],
  ];
  return <section className="project-note" data-testid="mt-local-inverse">
    <h2>{t("Preliminary 1D inversion", "Inversión 1D preliminar")}</h2>
    <p>{t("Exploratory fixed-thickness fit of Zxy. Every fifth sorted frequency is withheld. The raw-block parser has no independent official verification. Results do not establish geological truth or field coverage.",
      "Ajuste exploratorio de Zxy con espesor fijo. Se reserva cada quinta frecuencia ordenada. El lector de bloques no tiene verificación oficial independiente. Los resultados no establecen verdad geológica ni cobertura de campo.")}</p>
    <fieldset disabled={busy}>
      <legend>{t("Inverse parameters", "Parámetros de inversión")}</legend>
      <label className="select-control"><span>{t("Layer model", "Modelo de capas")}</span>
        <select className="select" value={controls.layers} onChange={e => change("layers", e.target.value)}>
          <option value="1">{t("Halfspace", "Semiespacio")}</option>
          <option value="2">{t("Two layers", "Dos capas")}</option>
        </select>
      </label>
      <div className="processing-controls">{fields.map(([key, label, bounds]) =>
        <label className="select-control" key={key}><span>{label} · {bounds}</span>
          <input className="select" type="number" step="any" value={controls[key]}
            onChange={e => change(key, e.target.value)}/>
        </label>)}</div>
      <button className="btn" disabled={!file || !options || !screenPassed} onClick={() => void run()}>
        {t("Run exploratory inversion", "Ejecutar inversión exploratoria")}
      </button>
    </fieldset>
    {!screenPassed && <p>{t("Complete a passing preliminary tensor screen first.", "Complete primero un control tensorial preliminar aprobado.")}</p>}
    {busy && <p role="status">{t("Inverting and bootstrapping…", "Invirtiendo y calculando bootstrap…")}{" "}
      <button className="btn" onClick={cancel}>{t("Cancel", "Cancelar")}</button></p>}
    {error && <p role="alert">{error}</p>}
    {result && <>
      <p role="status">{t("Exploratory result", "Resultado exploratorio")} · {result.sha256}</p>
      <dl>
        <div><dt>{t("Training component WRMS", "WRMS de componente de entrenamiento")}</dt><dd>{fmt(result.activeWrms)}</dd></div>
        <div><dt>{t("Withheld component WRMS", "WRMS de componente reservado")}</dt><dd>{fmt(result.withheldWrms)}</dd></div>
        <div><dt>{t("Solver", "Solver")}</dt><dd>{result.success ? t("Converged", "Convergió") : t("Not converged", "Sin convergencia")} · {result.stopReason}</dd></div>
        <div><dt>{t("Local identifiability", "Identificabilidad local")}</dt><dd>{result.identifiability}</dd></div>
        <div><dt>{t("Conditional bootstrap", "Bootstrap condicional")}</dt><dd>{result.uncertainty}</dd></div>
        <div><dt>{t("Sign-corrected Zyx training WRMS", "WRMS de entrenamiento Zyx con signo corregido")}</dt><dd>{fmt(result.otherComponent.training)}</dd></div>
        <div><dt>{t("Sign-corrected Zyx withheld WRMS", "WRMS reservado Zyx con signo corregido")}</dt><dd>{fmt(result.otherComponent.withheld)}</dd></div>
      </dl>
      <p>{t("Zyx is evaluated independently of the Zxy fit and is excluded from model selection.",
        "Zyx se evalúa independientemente del ajuste Zxy y se excluye de la selección del modelo.")}</p>
      <MtInverseEvaluation result={result} es={es}/>
      <p>{t("Conditional bootstrap draws completed", "Muestras bootstrap condicionales completadas")} ·
        {" "}{result.bootstrap.completed}/{result.bootstrap.requested} · {fmt(100 * result.bootstrap.confidence)}%</p>
      <table><thead><tr><th>{t("Layer", "Capa")}</th><th>ρ [Ω m]</th>
        <th>{t("Conditional lower [Ω m]", "Límite condicional inferior [Ω m]")}</th>
        <th>{t("Conditional upper [Ω m]", "Límite condicional superior [Ω m]")}</th></tr></thead>
        <tbody>{result.model.map((rho, i) => <tr key={i}><th scope="row">{i+1}</th><td>{fmt(rho)}</td>
          <td>{result.bootstrap.interval ? fmt(result.bootstrap.interval.lower[i]) : t("Unavailable", "No disponible")}</td>
          <td>{result.bootstrap.interval ? fmt(result.bootstrap.interval.upper[i]) : t("Unavailable", "No disponible")}</td></tr>)}</tbody>
      </table>
      <label className="select-control"><span>{t("Response", "Respuesta")}</span>
        <select className="select" value={curve} onChange={e => setCurve(e.target.value as typeof curve)}>
          <option value="apparent">{t("Apparent resistivity", "Resistividad aparente")}</option>
          <option value="phase">{t("Phase", "Fase")}</option>
        </select>
      </label>
      <Plot x={result.frequencies} title={curve === "apparent" ? t("Apparent resistivity", "Resistividad aparente") : t("Phase", "Fase")}
        xLabel={t("Frequency [Hz]", "Frecuencia [Hz]")} yLabel={curve === "apparent" ? "Ω m" : "°"}
        logX logY={curve === "apparent"} series={[
          { name: t("Observed Zxy", "Zxy observada"), values: result.observed[curve], points: true },
          { name: t("Predicted Zxy", "Zxy predicha"), values: result.predicted[curve], dashed: true },
        ]}/>
      <Plot x={result.frequencies} title={t("Independent Zyx normalized residuals", "Residuos normalizados independientes Zyx")}
        xLabel={t("Frequency [Hz]", "Frecuencia [Hz]")} yLabel={t("Residual [σ]", "Residuo [σ]")}
        logX zeroCentered series={[
          { name: t("Real", "Real"), values: result.otherComponent.realResidual, points: true },
          { name: t("Imaginary", "Imaginario"), values: result.otherComponent.imagResidual, points: true },
        ]}/>
      <p>{t("Zyx residuals are (1D prediction − sign-corrected observation) / component σ. Withheld frequencies are marked in the inspector below.",
        "Los residuos Zyx son (predicción 1D − observación con signo corregido) / σ del componente. El inspector indica las frecuencias reservadas.")}</p>
      <label className="select-control"><span>{t("Inspect frequency", "Inspeccionar frecuencia")}</span>
        <select className="select" value={selected} onChange={e => setSelected(Number(e.target.value))}>
          {result.frequencies.map((f, i) => <option key={i} value={i}>{fmt(f)} Hz</option>)}
        </select>
      </label>
      <p>{result.training[selected] ? t("Training", "Entrenamiento") : t("Withheld", "Reservada")} ·
        {" "}{t("Observed", "Observado")} {fmt(result.observed[curve][selected])} ·
        {" "}{t("Predicted", "Predicho")} {fmt(result.predicted[curve][selected])} {curve === "apparent" ? "Ω m" : "°"}</p>
      <p>{t("Bootstrap intervals are conditional on the fixed thickness, bounds, regularization and independent noise model.",
        "Los intervalos bootstrap dependen del espesor fijo, límites, regularización y modelo de ruido independiente.")}</p>
      <button className="btn" onClick={download}>{t("Export preliminary result", "Exportar resultado preliminar")}</button>
    </>}
  </section>;
}
