import { useMemo } from "react";
import type { FlatErtRow } from "../api/ert-flat-reference";

/** Acquisition-space reference, not a depth section or an inverted model. */
export function ErtFlatReferenceView({ rows, selected, onSelect, es }: {
  rows: FlatErtRow[]; selected: number; onSelect: (row: number) => void; es: boolean;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const fmt = (n: number) => n.toLocaleString(es ? "es-CL" : "en-US", { maximumSignificantDigits: 6 });
  const valid = useMemo(() => rows.filter(r => r.status === "computed" && r.midpoint_m !== null &&
    r.ab_span_m !== null && r.apparent_ohm_m !== null), [rows]);
  const limits = useMemo(() => {
    let xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity, magnitude = 0;
    for (const r of valid) {
      xmin = Math.min(xmin, r.midpoint_m!); xmax = Math.max(xmax, r.midpoint_m!);
      ymin = Math.min(ymin, r.ab_span_m!); ymax = Math.max(ymax, r.ab_span_m!);
      magnitude = Math.max(magnitude, Math.abs(r.apparent_ohm_m!));
    }
    return { xmin, xmax, ymin, ymax, magnitude };
  }, [valid]);
  const shown = useMemo(() => {
    const stride = Math.max(1, Math.ceil(valid.length / 1500));
    return valid.filter((r, i) => i % stride === 0 || r.row === selected);
  }, [valid, selected]);
  const current = rows[selected];
  const x = (v: number) => 90 + 550 * (limits.xmax === limits.xmin ? .5 : (v - limits.xmin) / (limits.xmax - limits.xmin));
  const y = (v: number) => 260 - 225 * (limits.ymax === limits.ymin ? .5 : (v - limits.ymin) / (limits.ymax - limits.ymin));
  const shade = (v: number) => {
    const strength = limits.magnitude ? Math.min(1, Math.abs(v) / limits.magnitude) : 0;
    return `hsl(${v < 0 ? 12 : 205} 75% ${75 - 35 * strength}%)`;
  };
  return <section className="project-note" aria-label={t("Flat ERT reference", "Referencia ERT plana")}>
    <h2>{t("Flat-halfspace reference", "Referencia de semiespacio plano")}</h2>
    <p>{t("Signed apparent resistivity = kR. The analytic factor uses horizontal distances only. Elevation is ignored, so this is a reference for acquisition QC, not a topographic correction or an inversion.",
      "Resistividad aparente con signo = kR. El factor analítico usa solo distancias horizontales. Se ignora la elevación. Esta referencia sirve para control de adquisición y no realiza corrección topográfica ni inversión.")}</p>
    {valid.length > 0 ? <>
      <svg role="img" aria-label={t("ERT midpoint and current span reference", "Referencia ERT de punto medio y separación de corriente")}
        viewBox="0 0 700 330" style={{ width: "100%", maxWidth: 850 }}>
        <path d="M90 35 V260 H640" stroke="currentColor" fill="none" />
        {[0, .5, 1].map(f => <g key={f} fontSize="12" fill="currentColor">
          <text x={90 + 550*f} y="278" textAnchor="middle">{fmt(limits.xmin + f*(limits.xmax-limits.xmin))}</text>
          <text x="82" y={264 - 225*f} textAnchor="end">{fmt(limits.ymin + f*(limits.ymax-limits.ymin))}</text>
        </g>)}
        {shown.map(r => <circle key={r.row} cx={x(r.midpoint_m!)} cy={y(r.ab_span_m!)} r={r.row === selected ? 7 : 3.5}
          fill={shade(r.apparent_ohm_m!)} stroke={r.row === selected ? "currentColor" : "none"}
          onClick={() => onSelect(r.row)} style={{ cursor: "pointer" }}>
          <title>{r.row + 1} · {fmt(r.apparent_ohm_m!)} Ω m</title>
        </circle>)}
        <text x="365" y="308" fill="currentColor" textAnchor="middle">{t("AB midpoint [m]", "Punto medio AB [m]")}</text>
        <text x="16" y="150" fill="currentColor" textAnchor="middle" transform="rotate(-90 16 150)">{t("AB horizontal span [m]", "Separación horizontal AB [m]")}</text>
      </svg>
      <p>{t("Blue indicates positive, red negative apparent resistivity. Colour intensity follows absolute magnitude.", "Azul indica resistividad aparente positiva y rojo negativa. La intensidad sigue la magnitud absoluta.")} {shown.length < valid.length &&
        t(`Showing ${shown.length} of ${valid.length} rows plus all rows in the export.`, `Se muestran ${shown.length} de ${valid.length} filas. La exportación conserva todas.`)}</p>
    </> : <p>{t("No valid horizontal factors could be computed.", "No se pudieron calcular factores horizontales válidos.")}</p>}
    <p>{t("Selected row", "Fila seleccionada")} {selected + 1} · {current?.status === "computed" && current.factor_m !== null && current.apparent_ohm_m !== null
      ? `k = ${fmt(current.factor_m)} m · ρa = ${fmt(current.apparent_ohm_m)} Ω m`
      : t("Reference unavailable", "Referencia no disponible")}</p>
    <p>{valid.length} / {rows.length} {t("computed rows. Invalid rows are retained in the receipt.", "filas calculadas. El recibo conserva las filas inválidas.")}</p>
  </section>;
}
