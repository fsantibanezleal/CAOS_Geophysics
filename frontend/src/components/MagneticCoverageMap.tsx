import { useEffect, useMemo, useState } from "react";
import { coverageClass, coverageProjection, coverageRows, type CoverageClass, type CoverageFilter } from "../api/magnetic-coverage";
import type { MagneticRow } from "../api/magnetic-result";

export function MagneticCoverageMap({ rows, selected, onSelect, es }: {
  rows: MagneticRow[]; selected: MagneticRow | null; onSelect: (row: MagneticRow) => void; es: boolean;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const labels: Record<CoverageClass, string> = {
    development: t("Development", "Desarrollo"), outer: t("Outer holdout", "Reserva externa"), excluded: t("QC excluded", "Excluido por QC"),
  };
  const [filter, setFilter] = useState<CoverageFilter>("all");
  useEffect(() => {
    if (selected && filter !== "all" && coverageClass(selected) !== filter && coverageRows(rows, filter).length) setFilter("all");
  }, [selected, filter, rows]);
  const visible = useMemo(() => coverageRows(rows, filter), [rows, filter]);
  const projection = useMemo(() => coverageProjection(rows), [rows]);
  const counts = useMemo(() => ({ development: coverageRows(rows, "development").length,
    outer: coverageRows(rows, "outer").length, excluded: coverageRows(rows, "excluded").length }), [rows]);
  const fmt = (v: number) => v.toLocaleString(es ? "es-CL" : "en-US", { maximumFractionDigits: 2 });
  const shade = (kind: CoverageClass) => kind === "development" ? "var(--color-accent)" : kind === "outer" ? "var(--color-fg)" : "var(--color-fg-subtle)";
  return <section className="project-note" data-testid="m04-spatial-coverage">
    <h3>{t("Spatial acquisition coverage", "Cobertura espacial de adquisición")}</h3>
    <p>{t("Original receiver positions on an equal-scale ENU map. Select a row to link its source line and residual spectrum. Excluded rows remain visible for QC.",
      "Posiciones originales de receptores en un mapa ENU a escala igual. Seleccione una fila para vincular su línea y espectro residual. Las filas excluidas siguen visibles para QC.")}</p>
    <label className="select-control"><span>{t("Coverage class", "Clase de cobertura")}</span>
      <select className="select" value={filter} onChange={event => {
        const next = event.target.value as CoverageFilter; setFilter(next);
        const first = coverageRows(rows, next)[0];
        if (first && next !== "all" && (!selected || coverageClass(selected) !== next)) onSelect(first);
      }}><option value="all">{t("All rows", "Todas las filas")} ({rows.length})</option>
        {(["development", "outer", "excluded"] as const).map(kind => <option key={kind} value={kind}>{labels[kind]} ({counts[kind]})</option>)}
      </select></label>
    {projection && <svg viewBox="0 0 790 345" role="img" aria-label={t("Magnetic acquisition coverage by partition", "Cobertura magnética por partición")}
      style={{ width: "100%", background: "var(--color-surface-2)" }}>
      <path d="M65 30 V280 H725" stroke="var(--color-border)" fill="none"/>
      {visible.map(row => <g key={row.row_id} onClick={() => onSelect(row)} style={{ cursor: "pointer" }}>
        {coverageClass(row) === "excluded" ? <rect x={projection.x(row.xyz_m[0])-4} y={projection.y(row.xyz_m[1])-4} width="8" height="8" fill={shade("excluded")}/> :
          <circle cx={projection.x(row.xyz_m[0])} cy={projection.y(row.xyz_m[1])} r={coverageClass(row) === "outer" ? 5 : 4}
            fill={coverageClass(row) === "outer" ? "none" : shade("development")} stroke={shade(coverageClass(row))} strokeWidth="2"/>}
        {selected?.row_id === row.row_id && <circle cx={projection.x(row.xyz_m[0])} cy={projection.y(row.xyz_m[1])} r="9" fill="none" stroke="currentColor" strokeWidth="2"/>}
        <title>{row.row_id} · {labels[coverageClass(row)]} · E {fmt(row.xyz_m[0])} m · N {fmt(row.xyz_m[1])} m</title>
      </g>)}
      <text x="395" y="320" textAnchor="middle">{t("Easting [m]", "Este [m]")}</text>
      <text x="20" y="155" transform="rotate(-90 20 155)" textAnchor="middle">{t("Northing [m]", "Norte [m]")}</text>
    </svg>}
    <p className="plot-note">● {labels.development} · ○ {labels.outer} · ■ {labels.excluded} · {t("Ring = selected row", "Anillo = fila seleccionada")}</p>
    {projection && <p className="plot-note">E {fmt(projection.xmin)}–{fmt(projection.xmax)} m · N {fmt(projection.ymin)}–{fmt(projection.ymax)} m</p>}
    <label className="select-control"><span>{t("Coverage row", "Fila de cobertura")}</span>
      <select className="select" value={visible.some(row => row.row_id === selected?.row_id) ? selected!.row_id : ""}
        disabled={!visible.length} onChange={event => { const row = visible.find(item => item.row_id === event.target.value); if (row) onSelect(row); }}>
        <option value="">{t("Select original row", "Seleccione fila original")}</option>
        {visible.map(row => <option key={row.row_id} value={row.row_id}>{row.row_id} · {row.group_id} · {labels[coverageClass(row)]}</option>)}
      </select></label>
    {selected && <p aria-live="polite">{selected.row_id} · {labels[coverageClass(selected)]} · {selected.qc_reason ?? t("No QC exclusion", "Sin exclusión QC")}</p>}
    <p className="plot-note">{t("This map shows acquisition partition coverage. It does not estimate subsurface resolution or interpolate between receivers.",
      "Este mapa muestra cobertura de particiones de adquisición. No estima resolución del subsuelo ni interpola entre receptores.")}</p>
  </section>;
}
