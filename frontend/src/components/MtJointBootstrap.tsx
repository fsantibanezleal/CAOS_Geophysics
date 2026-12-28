import { useState } from "react";
import type { MtMethod } from "../api/mt-contracts";
import { formatForCurrentLocale as format } from "../lib/number-format";
import { mtJointBootstrap } from "./mt-joint-bootstrap";

export function MtJointBootstrap({ method, es }: { method: MtMethod; es: boolean }) {
  const [selected, setSelected] = useState(0);
  const t = (en: string, sp: string) => es ? sp : en;
  if (method.model.length !== 2) return null;
  const joint = mtJointBootstrap(method.uncertainty, method.model);
  const point = joint.points[selected] ?? joint.points[0];
  const logs = method.model.map(Math.log);
  const range = (j: number): [number, number] => {
    const values = [...joint.points.map(p => p.log[j]), logs[j]];
    const lo = Math.min(...values), hi = Math.max(...values);
    const pad = Math.max((hi - lo) * .08, .01);
    return [lo - pad, hi + pad];
  };
  const xr = range(0), yr = range(1);
  const x = (v: number) => 76 + (v - xr[0]) / (xr[1] - xr[0]) * 448;
  const y = (v: number) => 260 - (v - yr[0]) / (yr[1] - yr[0]) * 232;
  return <section aria-label={t("Paired bootstrap layers", "Capas bootstrap emparejadas")}>
    <h3>{t("Paired layer uncertainty", "Incertidumbre conjunta de capas")}</h3>
    <p>{t("Each point pairs the two resistivities from one successful conditional draw. Axes use natural log spacing with resistivity labels. Failed draws are excluded.",
      "Cada punto empareja las dos resistividades de una muestra condicional exitosa. Los ejes usan escala logarítmica natural con etiquetas de resistividad. Se excluyen las muestras fallidas.")}</p>
    {joint.points.length > 0 && <>
      <svg viewBox="0 0 550 320" style={{ width: "100%", maxWidth: 650 }} role="img"
        aria-label={t("Paired resistivity scatter plot", "Gráfico de resistividad emparejada")}>
        <path d="M76 28 V260 H524" fill="none" stroke="currentColor" />
        {Array.from({ length: 5 }, (_, i) => {
          const a = xr[0] + (xr[1] - xr[0]) * i / 4, b = yr[0] + (yr[1] - yr[0]) * i / 4;
          return <g key={i} fill="currentColor" fontSize="11">
            <text x={x(a)} y={278} textAnchor="middle">{format(Math.exp(a))}</text>
            <text x={68} y={y(b) + 4} textAnchor="end">{format(Math.exp(b))}</text>
          </g>;
        })}
        {joint.points.map((p, i) => <circle key={p.seed} cx={x(p.log[0])} cy={y(p.log[1])}
          r={i === selected ? 6 : 3.5} fill={i === selected ? "var(--color-magenta)" : "var(--color-accent)"}
          onClick={() => setSelected(i)} />)}
        <path d={`M${x(logs[0]) - 5} ${y(logs[1])} h10 M${x(logs[0])} ${y(logs[1]) - 5} v10`}
          stroke="currentColor" strokeWidth="2" fill="none" />
        <g fill="currentColor" fontSize="13">
          <text x="300" y="306" textAnchor="middle">{t("Layer 1 ρ [Ω m]", "Capa 1 ρ [Ω m]")}</text>
          <text transform="translate(16 145) rotate(-90)" textAnchor="middle">{t("Layer 2 ρ [Ω m]", "Capa 2 ρ [Ω m]")}</text>
        </g>
      </svg>
      <p className="plot-note">{t("Cross: selected final model. Highlight: selected draw.",
        "Cruz: modelo final seleccionado. Resaltado: muestra seleccionada.")}</p>
      <label className="select-control"><span>{t("Inspect paired draw", "Inspeccionar muestra emparejada")}</span>
        <select className="select" value={selected < joint.points.length ? selected : 0}
          onChange={e => setSelected(Number(e.target.value))}>
          {joint.points.map((p, i) => <option key={p.seed} value={i}>{p.seed}</option>)}
        </select>
      </label>
      {point && <output>seed {point.seed} · ρ₁ {format(point.rho[0])} / ρ₂ {format(point.rho[1])} Ω m</output>}
    </>}
    <p>{t("Sample covariance of log resistivity [1]²", "Covarianza muestral de log resistividad [1]²")} ·
      {" "}{joint.covariance === null ? t("Unavailable", "No disponible") : format(joint.covariance)} ·
      {" "}{t("Pearson r", "r de Pearson")} {joint.correlation === null
        ? t("undefined", "indefinido") : format(joint.correlation)}</p>
    <p className="plot-note">{t("Descriptive dependence among successful draws only. Constant layers have undefined correlation. This does not establish geological covariance or simultaneous coverage.",
      "Dependencia descriptiva solo entre muestras exitosas. La correlación de capas constantes es indefinida. No establece covarianza geológica ni cobertura simultánea.")}</p>
  </section>;
}
