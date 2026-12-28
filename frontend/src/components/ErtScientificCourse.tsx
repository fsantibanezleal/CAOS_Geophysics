import { useState } from "react";
import { Callout, Equation, useShellLang } from "@fasl-work/caos-app-shell";
import { useSearchParams } from "react-router";
import control from "../../../docs/design/features/m07-slagdump-ert/synthetic-control.json";
import { ertLessons, flatWenner, lessonPosition } from "../data/ert-scientific-course";
import { formatNumber } from "../lib/number-format";

function useCourseLanguage() {
  const es = useShellLang() === "es";
  return {
    i: es ? 1 as const : 0 as const,
    t: (en: string, sp: string) => es ? sp : en,
    n: (v: number) => formatNumber(v, es ? "es-CL" : "en-US", { maximumSignificantDigits: 5 }),
  };
}

function MeasurementExercise() {
  const { t, n } = useCourseLanguage();
  const [row, setRow] = useState(0);
  const [swapped, setSwapped] = useState(false);
  const resistance = control.inverse.observed_r_ohm[row];
  return <section>
    <h3>{t("Inspect measurement polarity", "Inspeccionar la polaridad")}</h3>
    <label>{t("Synthetic reading index", "Índice de lectura sintética")}{" "}
      <input type="range" min="0" max={control.inverse.observed_r_ohm.length - 1} value={row}
        onChange={e => setRow(Number(e.target.value))} />
    </label>
    <p><label><input type="checkbox" checked={swapped} onChange={e => setSwapped(e.target.checked)} />
      {" "}{t("Exchange M and N", "Intercambiar M y N")}</label></p>
    <p aria-live="polite">{row} · {t("Recorded R", "R registrada")} = {n(resistance)} Ω ·
      {" "}{t("R with selected polarity", "R con la polaridad seleccionada")} = {n(swapped ? -resistance : resistance)} Ω</p>
    <p>{t("Current polarity stays fixed. Exchanging the potential electrodes reverses the sign of the voltage difference.",
      "La polaridad de corriente permanece fija. Intercambiar los electrodos de potencial invierte el signo de la diferencia de voltaje.")}</p>
  </section>;
}

function WennerExercise() {
  const { t, n } = useCourseLanguage();
  const [spacing, setSpacing] = useState(2);
  const [resistance, setResistance] = useState(1);
  const { factor, apparentResistivity } = flatWenner(spacing, resistance);
  return <section aria-label={t("Flat Wenner experiment", "Experimento Wenner plano")}>
    <h3>{t("Change the flat control", "Cambiar el control plano")}</h3>
    <svg viewBox="0 0 360 78" role="img" aria-label={t("Equally spaced A M N B electrodes", "Electrodos equiespaciados A M N B")}
      style={{ width: "100%", maxWidth: 480, color: "var(--color-fg)" }}>
      <path d="M 20 42 H 340" stroke="currentColor" strokeWidth="1.5" />
      {["A", "M", "N", "B"].map((name, j) => <g key={name} transform={'translate(' + (45 + j * 90) + ' 42)'}>
        <path d="M 0 -9 V 9" stroke="currentColor" strokeWidth="3" />
        <text y="-15" textAnchor="middle" fill="currentColor" fontSize="15">{name}</text>
      </g>)}
      <path d="M 45 58 H 135 M 45 54 V 62 M 135 54 V 62" stroke="currentColor" fill="none" />
      <text x="90" y="75" textAnchor="middle" fill="currentColor" fontSize="11">{n(spacing)} m</text>
    </svg>
    <p>{t("Spacing a", "Separación a")} · {n(spacing)} m</p>
    <input aria-label={t("Electrode spacing in metres", "Separación de electrodos en metros")} type="range"
      min="1" max="10" step="0.5" value={spacing} onChange={e => setSpacing(Number(e.target.value))} />
    <p>{t("Fixed resistance R", "Resistencia fija R")} · {n(resistance)} Ω</p>
    <input aria-label={t("Resistance in ohms", "Resistencia en ohmios")} type="range"
      min="0.1" max="5" step="0.1" value={resistance} onChange={e => setResistance(Number(e.target.value))} />
    <p aria-live="polite">{t("Geometric factor", "Factor geométrico")} k = {n(factor)} m ·
      {" "}{t("Apparent resistivity", "Resistividad aparente")} ρa = {n(apparentResistivity)} Ω m</p>
    <p>{t("The drawing is schematic. The computation assumes a flat half-space and equal spacing.",
      "El dibujo es esquemático. El cálculo supone un semiespacio plano y separación uniforme.")}</p>
  </section>;
}

function ValidationExercise() {
  const { t, n } = useCourseLanguage();
  const [split, setSplit] = useState<"stratified" | "blocked">("stratified");
  const [position, setPosition] = useState(0);
  const blocked = split === "blocked";
  const rows = blocked ? control.blocked_split.heldout_rows : control.split.heldout_rows;
  const row = rows[Math.min(position, rows.length - 1)];
  const model = blocked ? control.blocked_validation.heldout_log_r_rmse : control.inverse.heldout_log_r_rmse;
  const baseline = blocked ? control.blocked_validation.baseline_heldout_log_r_rmse : control.baseline.heldout_log_r_rmse;
  return <section>
    <h3>{t("Compare held-out evidence", "Comparar evidencia reservada")}</h3>
    <label>{t("Validation split", "Partición de validación")}{" "}
      <select value={split} onChange={e => { setSplit(e.target.value as typeof split); setPosition(0); }}>
        <option value="stratified">{t("Spacing-stratified", "Estratificada por separación")}</option>
        <option value="blocked">{t("Central spatial block", "Bloque espacial central")}</option>
      </select>
    </label>
    <p aria-live="polite">{t("Withheld readings", "Lecturas reservadas")}: {rows.length} ·
      {" "}{t("Model log-R RMSE", "RMSE de log-R del modelo")}: {n(model)} ·
      {" "}{t("Baseline", "Referencia")}: {n(baseline)} ·
      {" "}{t("Improvement", "Mejora")}: {n(100 * (1 - model / baseline))}%</p>
    <p>{t("The two scores come from separate fits and separate training-only baselines. The blocked receipt contains aggregate scores only.",
      "Las dos puntuaciones provienen de ajustes y referencias de entrenamiento distintos. El registro por bloque contiene solo puntuaciones agregadas.")}</p>
    {!blocked && <div>
      <label>{t("Inspect withheld reading", "Inspeccionar lectura reservada")}{" "}
        <input type="range" min="0" max={rows.length - 1} value={position}
          onChange={e => setPosition(Number(e.target.value))} />
      </label>
      <p aria-live="polite">{t("Source row index", "Índice de fila fuente")} {row} ·
        {" "}{t("Observed", "Observada")} {n(control.inverse.observed_r_ohm[row])} Ω ·
        {" "}{t("Predicted", "Predicha")} {n(control.inverse.predicted_r_ohm[row])} Ω ·
        {" "}{t("Signed residual (predicted − observed)", "Residuo con signo (predicho − observado)")} {n(control.inverse.signed_residual_r_ohm[row])} Ω</p>
    </div>}
  </section>;
}

function ModelExercise() {
  const { t, n } = useCourseLanguage();
  const [cell, setCell] = useState(0);
  const [field, setField] = useState<"model" | "coverage" | "truth">("model");
  const centers = control.inverse.model_cell_center_xz_m;
  const values = field === "model" ? control.inverse.model_resistivity_ohm_m :
    field === "coverage" ? control.inverse.coverage_log10_sensitivity_per_cell :
      control.synthetic_truth_comparison.truth_resistivity_ohm_m_at_parameter_cell_centers;
  const lo = Math.min(...values), hi = Math.max(...values);
  const xs = centers.map(p => p[0]), zs = centers.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs);
  const px = (x: number) => 24 + 552 * (x - x0) / (x1 - x0);
  const py = (z: number) => 16 + 180 * (z1 - z) / (z1 - z0);
  const [x, z] = centers[cell];
  const units = field === "coverage" ? "" : " Ω m";
  return <section>
    <h3>{t("Inspect a parameter cell", "Inspeccionar una celda de parámetros")}</h3>
    <label>{t("Displayed quantity", "Cantidad mostrada")}{" "}
      <select value={field} onChange={e => setField(e.target.value as typeof field)}>
        <option value="model">{t("Recovered resistivity", "Resistividad recuperada")}</option>
        <option value="coverage">{t("Sensitivity coverage", "Cobertura de sensibilidad")}</option>
        <option value="truth">{t("Synthetic truth", "Verdad sintética")}</option>
      </select>
    </label>
    <svg viewBox="0 0 600 224" role="img" aria-label={t("Parameter cell centers, select a cell using the slider below",
      "Centros de celdas, seleccione una celda con el control inferior")} style={{ width: "100%", color: "var(--color-fg)" }}>
      {centers.map(([cx, cz], j) => <circle key={j} cx={px(cx)} cy={py(cz)} r="2.4" fill="currentColor"
        opacity={0.15 + 0.8 * (values[j] - lo) / (hi - lo || 1)} />)}
      <circle cx={px(x)} cy={py(z)} r="6" fill="none" stroke="currentColor" strokeWidth="2" />
      <text x="24" y="216" fill="currentColor" fontSize="12">{t("x (m), z positive up (m)", "x (m), z positivo hacia arriba (m)")}</text>
    </svg>
    <p>{t("Darker marks indicate larger values. Axes are independently scaled. Range",
      "Las marcas más oscuras indican valores mayores. Los ejes tienen escalas independientes. Rango")} {n(lo)}–{n(hi)}{units}.</p>
    <label>{t("Cell index", "Índice de celda")}{" "}
      <input type="range" min="0" max={centers.length - 1} value={cell} onChange={e => setCell(Number(e.target.value))} />
    </label>
    <p aria-live="polite">{cell} · x = {n(x)} m · z = {n(z)} m · {n(values[cell])}{units}</p>
  </section>;
}

export function ErtScientificCourse({ view }: { view: "theory" | "implementation" }) {
  const { i, t } = useCourseLanguage();
  const [params, setParams] = useSearchParams();
  const index = lessonPosition(params.get("ert-lesson"));
  const lesson = ertLessons[index];
  const [revealed, setRevealed] = useState<string | null>(null);
  function go(next: number) {
    const p = new URLSearchParams(params);
    p.set("ert-lesson", ertLessons[next].id);
    setRevealed(null);
    setParams(p);
  }
  return <article className="method-article" data-course="m07">
    <h2>{t("M07 · Electrical resistivity tomography", "M07 · Tomografía de resistividad eléctrica")}</h2>
    <p>{t("Interactive lessons use the committed synthetic control. Field data remain provider-link-only.",
      "Las lecciones interactivas usan el control sintético versionado. Los datos de campo solo se enlazan al proveedor.")}</p>
    <nav aria-label={t("ERT course lessons", "Lecciones del curso ERT")}>
      <label>{t("Lesson", "Lección")}{" "}
        <select value={lesson.id} onChange={e => go(lessonPosition(e.target.value))}>
          {ertLessons.map(l => <option key={l.id} value={l.id}>{l.title[i]}</option>)}
        </select>
      </label>
      <p>
        <button type="button" className="btn" disabled={index === 0} onClick={() => go(index - 1)}>{t("Previous", "Anterior")}</button>
        {" "}{index + 1} / {ertLessons.length}{" "}
        <button type="button" className="btn" disabled={index === ertLessons.length - 1} onClick={() => go(index + 1)}>{t("Next", "Siguiente")}</button>
      </p>
    </nav>
    <section key={lesson.id}>
      <h3>{lesson.title[i]}</h3>
      {lesson.explanation.map((p, j) => <p key={j}>{p[i]}</p>)}
      <Equation tex={lesson.equation} caption={lesson.caption[i]} />
      {lesson.id === "measurement" && <MeasurementExercise />}
      {lesson.id === "geometry" && <WennerExercise />}
      {lesson.id === "validation" && <ValidationExercise />}
      {lesson.id === "interpretation" && <ModelExercise />}
      {view === "implementation" && <>
        <h3>{t("Reproduce locally", "Reproducir localmente")}</h3>
        <pre className="codeblock"><code>{lesson.command}</code></pre>
        <p>{t("Run from the repository root with the documented ERT environment. Replace DATA_ROOT with the authorized local data directory where required. The synthetic command writes a new receipt to the specified path.",
          "Ejecute desde la raíz con el entorno ERT documentado. Sustituya DATA_ROOT por el directorio local autorizado cuando corresponda. El comando sintético escribe un registro nuevo en la ruta indicada.")}</p>
      </>}
      <h3>{t("Check your reasoning", "Compruebe su razonamiento")}</h3>
      <p>{lesson.question[i]}</p>
      <button type="button" className="btn" aria-expanded={revealed === lesson.id}
        onClick={() => setRevealed(revealed === lesson.id ? null : lesson.id)}>
        {revealed === lesson.id ? t("Hide explanation", "Ocultar explicación") : t("Reveal explanation", "Mostrar explicación")}
      </button>
      {revealed === lesson.id && <p>{lesson.answer[i]}</p>}
      <Callout variant="honest" title={t("Interpretation boundary", "Límite de interpretación")}>{lesson.limit[i]}</Callout>
    </section>
    <h3>{t("Sources and evidence", "Fuentes y evidencia")}</h3>
    <ul>
      <li><a href="https://doi.org/10.1016/j.cageo.2017.07.011">Rücker et al. · pyGIMLi</a></li>
      <li><a href="https://www.pygimli.org/_examples_auto/3_ert/plot_02_ert_field_data/">{t("pyGIMLi field ERT example", "Ejemplo ERT de campo de pyGIMLi")}</a></li>
      <li><a href="https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/docs/design/features/m07-slagdump-ert/synthetic-control.json">{t("Recorded synthetic control", "Control sintético registrado")}</a></li>
    </ul>
  </article>;
}

