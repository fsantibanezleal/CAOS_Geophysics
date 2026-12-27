import { useEffect, useMemo, useState } from "react";
import { appBase, color } from "../science";

type Rock = { sheet_row: number; id: string | null; site: string | null; longitude: number | null;
  latitude: number | null; elevation_m: number | null; susceptibility_si: number; measurements: number; lithology: string | null };
type Survey = { schema: string; grid: number[][]; rocks: Rock[]; masked_cells: number; attribution: string;
  doi: string; field_inversion_eligible: false };
const pin = "6b820de501676a71ef7b4adf7a2ea433ba34893700dac30fa35edce528baa3b0";
const fmt = (v: number, es: boolean, digits = 3) => v.toLocaleString(es ? "es-CL" : "en-US", { maximumFractionDigits: digits });

export function MadoiMagneticWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [data, setData] = useState<Survey | null>(null), [error, setError] = useState("");
  const [selected, setSelected] = useState<number | null>(null), [layer, setLayer] = useState<"anomaly" | "rocks">("anomaly");
  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      try {
        const response = await fetch(appBase + "data/field/madoi/browser.json", { signal: controller.signal });
        if (!response.ok) throw new Error("Madoi source unavailable");
        const bytes = await response.arrayBuffer();
        const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(n => n.toString(16).padStart(2, "0")).join("");
        if (hash !== pin) throw new Error("Madoi source hash mismatch");
        const result = JSON.parse(new TextDecoder().decode(bytes)) as Survey;
        if (result.schema !== "m04-madoi-field-audit-1") throw new Error("Madoi schema mismatch");
        if (!controller.signal.aborted) setData(result);
      } catch (e) { if (!controller.signal.aborted) setError(String(e)); }
    })();
    return () => controller.abort();
  }, []);
  const plot = useMemo(() => {
    if (!data) return null;
    const rocks = data.rocks.filter(r => r.longitude !== null && r.latitude !== null);
    const xy = data.grid.map(r => [r[1], r[2]]);
    const bounds = layer === "anomaly" ? xy : rocks.map(r => [r.longitude!, r.latitude!]);
    const x0 = Math.min(...bounds.map(p => p[0])), x1 = Math.max(...bounds.map(p => p[0]));
    const y0 = Math.min(...bounds.map(p => p[1])), y1 = Math.max(...bounds.map(p => p[1]));
    // Scale longitude by cos(latitude) for approximately equal local ground distances.
    const cos = Math.cos((y0+y1)/2*Math.PI/180), scale = Math.min(690/((x1-x0)*cos), 400/(y1-y0));
    const left = 75 + (690 - (x1-x0)*cos*scale)/2;
    const bottom = 445 - (400 - (y1-y0)*scale)/2;
    const x = (lon: number) => left + (lon-x0)*cos*scale;
    const y = (lat: number) => bottom - (lat-y0)*scale;
    const lo = Math.min(...data.grid.map(r => r[3])), hi = Math.max(...data.grid.map(r => r[3]));
    const rockHi = Math.max(...data.rocks.map(r => r.susceptibility_si));
    return { rocks, x, y, lo, hi, rockHi, x0, x1, y0, y1 };
  }, [data, layer]);
  return <div className="page-body wide workbench processing-workbench">
    <aside className="instrument-sidebar processing-sidebar"><nav className="processing-actions">
      <button className="btn" onClick={onCurated}>{t("Return to experiments", "Volver a experimentos")}</button></nav>
      <div className="instrument-brand"><span className="small-caps">M04 · MADOI</span>
        <h1>{t("Madoi magnetic survey", "Levantamiento magnético de Madoi")}</h1>
        <p>{t("UAV anomaly grid and independent surface rock measurements, Qinghai, China.", "Grilla de anomalía UAV y mediciones independientes de rocas superficiales, Qinghai, China.")}</p></div>
      <label className="select-control"><span>{t("Map layer", "Capa del mapa")}</span><select className="select" value={layer}
        onChange={e => { setLayer(e.target.value as typeof layer); setSelected(null); }}>
        <option value="anomaly">{t("Magnetic anomaly", "Anomalía magnética")}</option>
        <option value="rocks">{t("Rock susceptibility", "Susceptibilidad de rocas")}</option></select></label>
      <p className="project-note"><a href="https://doi.org/10.5281/zenodo.14942171">Jiao, Liguo · Zenodo · CC BY 4.0</a></p>
    </aside>
    <main className="instrument-main processing-main">
      {error && <p role="alert">{error}</p>}{!data && !error && <p role="status">{t("Loading survey…", "Cargando levantamiento…")}</p>}
      {data && plot && <>
        <section className="processing-summary"><span>{data.grid.length.toLocaleString()} {t("valid grid cells", "celdas válidas")}</span>
          <span>{data.masked_cells.toLocaleString()} {t("uncovered cells", "celdas sin cobertura")}</span>
          <span>{data.rocks.length} {t("rock records", "registros de rocas")}</span></section>
        <section className="project-note"><h2>{layer === "anomaly" ? t("Gridded magnetic anomaly", "Anomalía magnética en grilla") : t("Surface rock susceptibility", "Susceptibilidad superficial")}</h2>
          <svg viewBox="0 0 820 490" role="img" aria-label={t("Geographic magnetic survey map", "Mapa geográfico magnético")}
            style={{ width: "100%", background: "var(--color-surface-2)" }}>
            <path d="M75 25 V445 H795" fill="none" stroke="var(--color-border)" />
            {layer === "anomaly" ? data.grid.map(([id, lon, lat, value]) =>
              <circle key={id} cx={plot.x(lon)} cy={plot.y(lat)} r="2.4" fill={color(value, [plot.lo, plot.hi], "field")}
                stroke={selected === id ? "currentColor" : undefined} strokeWidth={selected === id ? 2 : 0}
                onClick={() => setSelected(id)}><title>{id} · {fmt(value, es)}</title></circle>)
              : plot.rocks.map(r => <circle key={r.sheet_row} cx={plot.x(r.longitude!)} cy={plot.y(r.latitude!)}
                r={selected === r.sheet_row ? 9 : 6} fill={color(r.susceptibility_si, [0, plot.rockHi], "field")}
                onClick={() => setSelected(r.sheet_row)}><title>{r.site ?? r.id} · {r.susceptibility_si} SI</title></circle>)}
            <text x="430" y="478" textAnchor="middle">{t("Longitude (° E)", "Longitud (° E)")}</text>
            <text x="20" y="230" transform="rotate(-90 20 230)" textAnchor="middle">{t("Latitude (° N)", "Latitud (° N)")}</text>
            {[0,.25,.5,.75,1].map(f => {
              const lon = plot.x0 + f*(plot.x1-plot.x0), lat = plot.y0 + f*(plot.y1-plot.y0);
              return <g key={f} fill="currentColor" fontSize="11">
                <path d={`M${plot.x(lon)} 445 v5 M70 ${plot.y(lat)} h5`} stroke="var(--color-border)"/>
                <text x={plot.x(lon)} y="462" textAnchor="middle">{fmt(lon, es, 3)}</text>
                <text x="67" y={plot.y(lat)+4} textAnchor="end">{fmt(lat, es, 3)}</text>
              </g>;
            })}
          </svg>
          <div aria-label={t("Colour scale", "Escala de color")} style={{ display: "flex", alignItems: "center", gap: ".75rem" }}>
            <span>{fmt(layer === "anomaly" ? plot.lo : 0, es, 7)}</span>
            <span style={{ flex: 1, height: ".7rem", background: `linear-gradient(to right, ${[0,.25,.5,.75,1].map(v => color(v, [0,1], "field")).join(",")})` }}/>
            <span>{fmt(layer === "anomaly" ? plot.hi : plot.rockHi, es, 7)} {layer === "rocks" ? "SI" : ""}</span>
          </div>
          <p className="plot-note">{layer === "anomaly"
            ? t("Workbook anomaly values · unit not specified in the worksheet. Gridded, downward-continued data.", "Valores de anomalía de la hoja · unidad no especificada. Datos interpolados y continuados hacia abajo.")
            : t("Colour represents SI susceptibility. Only records with explicit coordinates are mapped.", "El color representa susceptibilidad SI. Solo se muestran registros con coordenadas explícitas.")}</p>
          {selected !== null && (layer === "anomaly" ? <p data-testid="selected-observation">{(() => { const r = data.grid.find(v => v[0] === selected); return r ? `Row ${r[0]} · ${fmt(r[1], es, 6)}° / ${fmt(r[2], es, 6)}° · ${fmt(r[3], es)}` : ""; })()}</p>
            : <p data-testid="selected-observation">{(() => { const r = data.rocks.find(v => v.sheet_row === selected); return r ? `${r.id || r.site || r.sheet_row} · ${fmt(r.susceptibility_si, es, 7)} SI · ${r.measurements}` : ""; })()}</p>)}
        </section>
        <section className="project-note"><h2>{t("Rock observations", "Observaciones de rocas")}</h2>
          <div style={{ overflowX: "auto" }}><table><thead><tr><th>{t("Sheet row", "Fila")}</th><th>{t("Site", "Sitio")}</th><th>χ [SI]</th><th>n</th><th>{t("Inspect", "Inspección")}</th></tr></thead>
            <tbody>{data.rocks.map(r => <tr key={r.sheet_row}><td>{r.sheet_row}</td><td>{r.site ?? r.id ?? "—"}</td>
              <td>{fmt(r.susceptibility_si, es, 7)}</td><td>{r.measurements}</td><td><button className="btn" onClick={() => { setLayer("rocks"); setSelected(r.sheet_row); }}
                aria-label={t(`View row ${r.sheet_row}`, `Ver fila ${r.sheet_row}`)}>{t("Inspect", "Inspeccionar")}</button></td></tr>)}</tbody></table></div></section>
        <section className="project-note"><h2>{t("Interpretation limits", "Límites de interpretación")}</h2>
          <p>{t("Surface samples do not define a 3D susceptibility model. The release lacks receiver elevations, a declared inducing field and independent noise covariance. This grid cannot validate an induced-only inversion.", "Las muestras superficiales no definen un modelo 3D. La publicación no incluye elevaciones de receptores, campo inductor declarado ni covarianza de ruido independiente. Esta grilla no valida una inversión exclusivamente inducida.")}</p>
          <a href="https://doi.org/10.5281/zenodo.14942171">{data.attribution} · CC BY 4.0</a>
        </section>
      </>}
    </main>
  </div>;
}
