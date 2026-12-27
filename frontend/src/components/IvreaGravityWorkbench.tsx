import { useEffect, useMemo, useState } from "react";
import { appBase, color } from "../science";

type Survey = { schema: string; rows: number[][]; attribution: string; reported_uncertainty_mgal: number };
const pin = "c1edc20bcfc41538c276b232f4bed2c45815b7f0fdc45fe11b414e7cc32e4ab6";

export function IvreaGravityWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [survey, setSurvey] = useState<Survey | null>(null), [error, setError] = useState("");
  const [quantity, setQuantity] = useState(7), [selected, setSelected] = useState(0);
  const [density, setDensity] = useState(2670);
  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      try {
        const response = await fetch(appBase + "data/field/ivrea/browser.json", { signal: controller.signal });
        if (!response.ok) throw new Error("Ivrea source unavailable");
        const bytes = await response.arrayBuffer();
        const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(n => n.toString(16).padStart(2, "0")).join("");
        if (hash !== pin) throw new Error("Ivrea source hash mismatch");
        const data = JSON.parse(new TextDecoder().decode(bytes)) as Survey;
        if (data.schema !== "gravity-ivrea-audit-1" || data.rows.length !== 206) throw new Error("Ivrea schema mismatch");
        if (!controller.signal.aborted) setSurvey(data);
      } catch (e) { if (!controller.signal.aborted) setError(String(e)); }
    })();
    return () => controller.abort();
  }, []);
  const plot = useMemo(() => {
    if (!survey) return null;
    const rows = survey.rows, cos = Math.cos(46 * Math.PI/180);
    const west = Math.min(...rows.map(r => r[2])), east = Math.max(...rows.map(r => r[2]));
    const south = Math.min(...rows.map(r => r[3])), north = Math.max(...rows.map(r => r[3]));
    const scale = Math.min(640 / ((east-west)*cos), 360 / (north-south));
    const x = (v: number) => 80 + (640-(east-west)*cos*scale)/2 + (v-west)*cos*scale;
    const y = (v: number) => 395 - (360-(north-south)*scale)/2 - (v-south)*scale;
    const min = Math.min(...rows.map(r => r[quantity])), max = Math.max(...rows.map(r => r[quantity]));
    return { x, y, min, max, west, east, south, north };
  }, [survey, quantity]);
  const fmt = (v: number, digits = 2) => v.toLocaleString(es ? "es-CL" : "en-US", { maximumFractionDigits: digits });
  const names: Record<number, string> = { 4: t("Elevation [m]", "Elevación [m]"), 5: t("Observed gravity [mGal]", "Gravedad observada [mGal]"),
    6: t("Free-air anomaly [mGal]", "Anomalía de aire libre [mGal]"), 7: t("Bouguer anomaly [mGal]", "Anomalía de Bouguer [mGal]") };
  const row = survey?.rows[selected];
  return <div className="page-body wide workbench processing-workbench">
    <aside className="instrument-sidebar processing-sidebar"><nav className="processing-actions"><button className="btn" onClick={onCurated}>{t("Return to experiments", "Volver a experimentos")}</button></nav>
      <div className="instrument-brand"><span className="small-caps">M02 · IVREA</span><h1>{t("Ivrea gravity stations", "Estaciones gravimétricas de Ivrea")}</h1>
        <p>{t("Measured stations and published gravity reductions in the Western Alps.", "Estaciones medidas y reducciones gravimétricas publicadas en los Alpes occidentales.")}</p></div>
      <label className="select-control"><span>{t("Mapped quantity", "Magnitud del mapa")}</span><select className="select" value={quantity} onChange={e => setQuantity(Number(e.target.value))}>
        {Object.entries(names).map(([key, name]) => <option key={key} value={key}>{name}</option>)}</select></label>
      <label className="range-control"><span>{t("Comparison density", "Densidad de comparación")} · {density} kg/m³</span>
        <input type="range" min="1800" max="3500" step="10" value={density} onChange={e => setDensity(Number(e.target.value))}/></label>
      <p className="project-note"><a href="https://doi.org/10.5281/zenodo.10075734">Scarponi et al. · Zenodo · CC BY 4.0</a></p>
    </aside><main className="instrument-main processing-main">
      {error && <p role="alert">{error}</p>}{!survey && !error && <p role="status">{t("Loading stations…", "Cargando estaciones…")}</p>}
      {survey && plot && row && <><section className="processing-summary"><span>{survey.rows.length} {t("stations", "estaciones")}</span><span>1 mGal {t("reported uncertainty", "incertidumbre publicada")}</span></section>
        <section className="project-note"><h2>{names[quantity]}</h2>
          <svg viewBox="0 0 800 450" role="img" aria-label={t("Ivrea station map", "Mapa de estaciones de Ivrea")} style={{ width: "100%", background: "var(--color-surface-2)" }}>
            <path d="M80 35 V395 H720" stroke="var(--color-border)" fill="none"/>
            {survey.rows.map((r, i) => <circle key={r[1]} cx={plot.x(r[2])} cy={plot.y(r[3])} r={i === selected ? 7 : 4}
              fill={color(r[quantity], [plot.min, plot.max], "field")} stroke={i === selected ? "currentColor" : "none"} onClick={() => setSelected(i)}>
              <title>{`${r[1]} · ${fmt(r[quantity], 3)}`}</title></circle>)}
            <text x="400" y="435" textAnchor="middle">{t("Longitude (° E)", "Longitud (° E)")}</text>
            <text x="19" y="220" transform="rotate(-90 19 220)" textAnchor="middle">{t("Latitude (° N)", "Latitud (° N)")}</text>
            {[0,.5,1].map(f => <g key={f} fontSize="12" fill="currentColor"><text x={plot.x(plot.west+f*(plot.east-plot.west))} y="413" textAnchor="middle">{fmt(plot.west+f*(plot.east-plot.west), 2)}</text>
              <text x="72" y={plot.y(plot.south+f*(plot.north-plot.south))+4} textAnchor="end">{fmt(plot.south+f*(plot.north-plot.south), 2)}</text></g>)}
          </svg>
          <div style={{ display: "flex", alignItems: "center", gap: ".75rem" }}><span>{fmt(plot.min)}</span><span style={{ flex: 1, height: ".7rem", background: `linear-gradient(to right, ${[0,.25,.5,.75,1].map(v => color(v, [0,1], "field")).join(",")})` }}/><span>{fmt(plot.max)}</span></div>
        </section>
        <section className="project-note"><h2>{t("Station measurements", "Mediciones por estación")}</h2>
          <label className="select-control"><span>{t("Station", "Estación")}</span><select className="select" value={selected} onChange={e => setSelected(Number(e.target.value))}>
            {survey.rows.map((r,i) => <option key={r[1]} value={i}>{r[1]}</option>)}</select></label>
          <dl>{Object.entries(names).map(([key, name]) => <div key={key}><dt>{name}</dt><dd>{fmt(row[Number(key)], 3)}</dd></div>)}</dl>
          <p>{fmt(row[2], 6)}° E · {fmt(row[3], 6)}° N · {t("Source index", "Índice original")} {row[0]}</p></section>
        <section className="project-note"><h2>{t("Reduction difference and slab comparison", "Diferencia de reducción y comparación de lámina")}</h2>
          <p>{t("Each point is one published station. Compare the published free-air minus Bouguer anomaly with an infinite slab at the selected density. Elevation is used as a comparison height, without asserting a common datum.", "Cada punto es una estación publicada. Compare la anomalía de aire libre menos Bouguer con una lámina infinita a la densidad seleccionada. La elevación se usa como altura de comparación sin afirmar un datum común.")}</p>
          <SlabComparison rows={survey.rows} density={density} selected={selected} select={setSelected} es={es}/>
          <p>{t("Infinite slab: 2πGρh. The difference from the published reductions may include curvature, terrain and reference conventions. It cannot be attributed to terrain alone.", "Lámina infinita: 2πGρh. La diferencia con las reducciones publicadas puede incluir curvatura, terreno y convenciones de referencia. No se atribuye solo al terreno.")}</p>
        </section>
        <section className="project-note"><h2>{t("Interpretation limits", "Límites de interpretación")}</h2>
          <p>{t("Published free-air and Bouguer anomalies are processed products. The release reports 1 mGal uncertainty without a station covariance or an explicit receiver-height datum. The stations do not provide independent subsurface density truth.", "Las anomalías de aire libre y Bouguer son productos procesados. La publicación informa 1 mGal de incertidumbre sin covarianza por estación ni datum explícito de altura del receptor. Las estaciones no aportan una verdad independiente de densidad subsuperficial.")}</p>
          <a href="https://doi.org/10.1093/gji/ggaa263">{survey.attribution} · GJI</a></section>
      </>}
    </main></div>;
}

export function SlabComparison({ rows, density, selected, select, es }: { rows: number[][]; density: number;
  selected: number; select: (i: number) => void; es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const coefficient = 2 * Math.PI * 6.67430e-11 * 1e5;
  const points = rows.map(r => ({ h: r[4], difference: r[6]-r[7], slab: coefficient*density*r[4] }));
  const xmin = Math.min(0, ...points.map(p => p.h)), xmax = Math.max(...points.map(p => p.h))*1.05;
  const ymin = Math.min(0, ...points.map(p => p.difference), ...points.map(p => p.slab));
  const ymax = Math.max(...points.map(p => p.difference), coefficient*density*xmax)*1.05;
  const x = (v: number) => 72 + (v-xmin)/(xmax-xmin)*650;
  const y = (v: number) => 310 - (v-ymin)/(ymax-ymin)*270;
  const p = points[selected];
  return <><svg viewBox="0 0 780 365" role="img" aria-label={t("Gravity reduction comparison", "Comparación de reducciones gravimétricas")} style={{ width: "100%", background: "var(--color-surface-2)" }}>
    <path d="M72 40 V310 H722" stroke="var(--color-border)" fill="none"/>
    <line x1={x(xmin)} y1={y(coefficient*density*xmin)} x2={x(xmax)} y2={y(coefficient*density*xmax)} stroke="currentColor" strokeDasharray="5 4" strokeWidth="2"/>
    {points.map((v,i) => <circle key={rows[i][1]} cx={x(v.h)} cy={y(v.difference)} r={i === selected ? 6 : 3.5}
      fill={i === selected ? "currentColor" : color(v.difference-v.slab, [-15,15], "field")} onClick={() => select(i)}>
      <title>{`${rows[i][1]} · ${v.difference.toFixed(3)} mGal`}</title></circle>)}
    <text x="390" y="350" textAnchor="middle">{t("Elevation [m]", "Elevación [m]")}</text>
    <text x="18" y="180" transform="rotate(-90 18 180)" textAnchor="middle">FA − BA [mGal]</text>
    {[0,.5,1].map(f => <g key={f} fontSize="12" fill="currentColor"><text x={x(xmin+f*(xmax-xmin))} y="326" textAnchor="middle">{Math.round(xmin+f*(xmax-xmin))}</text>
      <text x="64" y={y(ymin+f*(ymax-ymin))+4} textAnchor="end">{(ymin+f*(ymax-ymin)).toFixed(1)}</text></g>)}
  </svg><p aria-live="polite">{t("Station", "Estación")} {rows[selected][1]} · FA − BA {p.difference.toFixed(3)} mGal · {t("Slab", "Lámina")} {p.slab.toFixed(3)} mGal · Δ {(p.difference-p.slab).toFixed(3)} mGal</p>
    <p>{t("Dashed line: infinite slab. Point colour: published difference minus slab, clipped at ±15 mGal.", "Línea discontinua: lámina infinita. Color: diferencia publicada menos lámina, limitado a ±15 mGal.")}</p></>;
}
