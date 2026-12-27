import { useState } from "react";
import { evaluateGravityPoint, readGravityTransform, type TransformView } from "../api/gravity-transform-view";
import { color } from "../science";
import { formatNumber } from "../lib/number-format";

export function GravityTransformReader({es,onCurated}: {es:boolean; onCurated:()=>void}) {
  const t = (en:string,sp:string) => es ? sp : en;
  const [result,setResult] = useState<File|null>(null), [receipt,setReceipt] = useState<File|null>(null);
  const [view,setView] = useState<TransformView|null>(null), [error,setError] = useState("");
  const [height,setHeight] = useState(0), [quantity,setQuantity] = useState<"values"|"sigma">("values"), [selected,setSelected] = useState(0);
  const [stationQuantity,setStationQuantity] = useState<"residual"|"observed"|"predicted">("residual");
  const [pointX,setPointX] = useState(""), [pointY,setPointY] = useState(""), [pointZ,setPointZ] = useState("");
  const [pointResult,setPointResult] = useState<{value:number;nearest:number}|null>(null), [pointError,setPointError] = useState("");
  function calculatePoint() {
    setPointResult(null); setPointError("");
    try {
      if (![pointX,pointY,pointZ].every(v=>v.trim())) throw new Error(t("Enter all three coordinates.","Ingrese las tres coordenadas."));
      setPointResult(evaluateGravityPoint(view!,Number(pointX),Number(pointY),Number(pointZ)));
    } catch (e) {setPointError(e instanceof Error ? e.message : String(e));}
  }
  const [busy,setBusy] = useState(false);
  const fmt = (n:number) => formatNumber(n,es?"es-CL":"en-US",{maximumFractionDigits:4});
  async function load() {
    if (!result || !receipt) return;
    setBusy(true); setError(""); setView(null);
    try { const data = await readGravityTransform(result,receipt); setView(data); setHeight(0); setSelected(0); }
    catch (e) {setError(e instanceof Error ? e.message : String(e));}
    finally {setBusy(false);}
  }
  const grid = view?.grids[height], station = view?.stations[selected];
  const vals = grid?.[quantity].filter((v):v is number => v !== null) ?? [];
  const low = vals.length ? Math.min(...vals) : 0, high = vals.length ? Math.max(...vals) : 1;
  // Use a single metric scale on both axes. Grid nodes are centred on their coordinates.
  const scale = view ? Math.min(570 / (view.x.at(-1)!-view.x[0]), 350 / (view.y.at(-1)!-view.y[0])) : 1;
  const ox = view ? 385 - (view.x.at(-1)!-view.x[0])*scale/2 : 0;
  const oy = view ? 205 + (view.y.at(-1)!-view.y[0])*scale/2 : 0;
  const px = (x:number) => ox + (x-(view?.x[0]??0))*scale;
  const py = (y:number) => oy - (y-(view?.y[0]??0))*scale;
  const stationValues = view?.stations.map(s => s[stationQuantity]).filter((v):v is number => v !== null) ?? [];
  const stationMax = Math.max(1e-12,...stationValues.map(Math.abs));
  const stationMin = stationValues.length ? Math.min(...stationValues) : 0;
  const stationHigh = stationValues.length ? Math.max(...stationValues) : 1;
  return <div className="page-body wide workbench processing-workbench">
    <aside className="instrument-sidebar processing-sidebar">
      <nav className="processing-actions"><button className="btn" onClick={onCurated}>{t("Return to experiments","Volver a experimentos")}</button></nav>
      <div className="instrument-brand"><span className="instrument-kicker">M01 · GRAVITY</span><h1>{t("Equivalent-source results","Resultados de fuentes equivalentes")}</h1></div>
      <div className="processing-controls">
        <label className="select-control"><span>{t("Native result.json","result.json nativo")}</span><input className="select" type="file" accept=".json" onChange={e => {setResult(e.target.files?.[0]??null);setView(null);}}/></label>
        <label className="select-control"><span>{t("Native receipt.json","receipt.json nativo")}</span><input className="select" type="file" accept=".json" onChange={e => {setReceipt(e.target.files?.[0]??null);setView(null);}}/></label>
        <button className="btn" disabled={!result||!receipt||busy} onClick={() => void load()}>{t("Verify and open","Verificar y abrir")}</button>
        {view && <>
          <label className="select-control"><span>{t("Continuation height [m]","Altura de continuación [m]")}</span><select className="select" value={height} onChange={e=>setHeight(Number(e.target.value))}>{view.grids.map((g,i)=><option key={i} value={i}>{fmt(g.height)}</option>)}</select></label>
          <label className="select-control"><span>{t("Grid quantity","Magnitud de grilla")}</span><select className="select" value={quantity} onChange={e=>setQuantity(e.target.value as typeof quantity)}><option value="values">{t("Predicted gravity","Gravedad predicha")}</option><option value="sigma">{t("Conditional SD","Desv. estándar condicional")}</option></select></label>
        </>}
      </div>
    </aside>
    <main>
      <p className="project-note">{t("Open the result and receipt from a native M01 transform export. Files remain in this browser. The receipt checks byte consistency and does not authenticate the author.","Abra el resultado y recibo exportados por la transformación M01. Los archivos permanecen en el navegador. El recibo verifica los bytes y no autentica al autor.")}</p>
      {error && <p role="alert">{error}</p>}
      {view && grid && station && <>
        <figure className="processing-plot"><figcaption><strong>{t("Continued gravity grid","Grilla gravimétrica continuada")}</strong> · {fmt(grid.height)} m · mGal</figcaption>
          <svg viewBox="0 0 720 460" role="img" aria-label={t("Masked equivalent-source grid","Grilla enmascarada de fuentes equivalentes")}>
            <path d="M78 18V398H690" fill="none" stroke="currentColor"/>
            {grid[quantity].map((v,i)=>v===null?null:<rect key={i} x={px(view.x[i%view.x.length])-(view.x[1]-view.x[0])*scale/2} y={py(view.y[Math.floor(i/view.x.length)])-(view.y[1]-view.y[0])*scale/2} width={(view.x[1]-view.x[0])*scale+0.2} height={(view.y[1]-view.y[0])*scale+0.2} fill={color(v,[low,high],"field")}/>)}
            {view.stations.map((s,i)=><circle key={s.id} cx={px(s.x)} cy={py(s.y)} r={i===selected?6:2.5} fill={s.partition==="holdout"?"white":"currentColor"} stroke="currentColor" onClick={()=>setSelected(i)}><title>{s.id} · {s.partition}</title></circle>)}
            <text x={px(view.x[0])} y="413" textAnchor="middle" fill="currentColor">{fmt(view.x[0])}</text><text x={px(view.x.at(-1)!)} y="413" textAnchor="middle" fill="currentColor">{fmt(view.x.at(-1)!)}</text>
            <text x="370" y="441" textAnchor="middle" fill="currentColor">E [m]</text><text transform="translate(16 215) rotate(-90)" textAnchor="middle" fill="currentColor">N [m]</text>
            <text x="70" y={py(view.y.at(-1)!)} textAnchor="end" fill="currentColor">{fmt(view.y.at(-1)!)}</text><text x="70" y={py(view.y[0])} textAnchor="end" fill="currentColor">{fmt(view.y[0])}</text>
          </svg>
          <p>{t("Covered range","Rango cubierto")}: {fmt(low)} – {fmt(high)} mGal · {t("Blank cells lack support","Las celdas vacías carecen de soporte")}</p>
        </figure>
        <section><h2>{t("Evaluate at a coordinate","Evaluar en una coordenada")}</h2>
          <p>{t("Evaluate the exported equivalent-source model in the same metric coordinate frame. The point must lie inside the training hull and coverage radius.","Evalúe el modelo exportado en el mismo marco métrico. El punto debe estar dentro de la envolvente y radio de cobertura del entrenamiento.")}</p>
          <div className="processing-controls">
            {[[t("Easting [m]","Este [m]"),pointX,setPointX],[t("Northing [m]","Norte [m]"),pointY,setPointY],[t("Upward [m]","Altura [m]"),pointZ,setPointZ]].map(([label,val,set])=><label className="select-control" key={String(label)}><span>{String(label)}</span><input className="select" type="number" step="any" value={String(val)} onChange={e=>{(set as (v:string)=>void)(e.target.value);setPointResult(null);setPointError("");}}/></label>)}
            <button className="btn" onClick={calculatePoint}>{t("Calculate point","Calcular punto")}</button>
          </div>
          {pointError && <p role="alert">{pointError}</p>}
          {pointResult && <p role="status">g = {fmt(pointResult.value)} mGal · {t("Nearest training station","Estación de entrenamiento más cercana")} {fmt(pointResult.nearest)} m</p>}
        </section>
        <section><h2>{t("Station and holdout","Estación y datos retenidos")}</h2>
          <label className="select-control"><span>{t("Station map quantity","Magnitud del mapa de estaciones")}</span><select className="select" value={stationQuantity} onChange={e=>setStationQuantity(e.target.value as typeof stationQuantity)}>
            <option value="residual">{t("Predicted − observed","Predicho − observado")}</option><option value="observed">{t("Observed","Observado")}</option><option value="predicted">{t("Predicted","Predicho")}</option>
          </select></label>
          <figure className="processing-plot"><figcaption>{t("Station distribution","Distribución de estaciones")} · mGal</figcaption>
            <svg viewBox="0 0 720 460" role="img" aria-label={t("Station residual map","Mapa de residuos por estación")}>
              <path d="M78 18V398H690" fill="none" stroke="currentColor"/>
              {view.stations.map((s,i) => { const v=s[stationQuantity]; return <circle key={s.id} cx={px(s.x)} cy={py(s.y)} r={i===selected?7:4}
                fill={v===null?"none":color(v,stationQuantity==="residual"?[-stationMax,stationMax]:[stationMin,stationHigh],"field")}
                stroke="currentColor" strokeWidth={s.partition==="holdout"?1.8:0.6} onClick={()=>setSelected(i)}>
                <title>{s.id} · {s.partition} · {v===null?"–":fmt(v)+" mGal"}</title></circle>; })}
              <text x="370" y="441" textAnchor="middle" fill="currentColor">E [m]</text><text transform="translate(16 215) rotate(-90)" textAnchor="middle" fill="currentColor">N [m]</text>
            </svg>
            <p>{t("Outlined holdout stations are excluded from fitting. Empty markers have no supported prediction.","Las estaciones retenidas con borde se excluyen del ajuste. Los símbolos vacíos carecen de predicción soportada.")}</p>
          </figure>
          <label className="select-control"><span>{t("Station","Estación")}</span><select className="select" aria-label={t("Station","Estación")} value={selected} onChange={e=>setSelected(Number(e.target.value))}>{view.stations.map((s,i)=><option key={s.id} value={i}>{s.id}</option>)}</select></label>
          <dl><div><dt>{t("Partition","Partición")}</dt><dd>{station.partition}</dd></div><div><dt>{t("Observed","Observado")}</dt><dd>{fmt(station.observed)} mGal</dd></div>
          <div><dt>{t("Predicted","Predicho")}</dt><dd>{station.predicted===null?"–":fmt(station.predicted)+" mGal"}</dd></div>
          <div><dt>{t("Residual (predicted − observed)","Residuo (predicho − observado)")}</dt><dd>{station.residual===null?"–":fmt(station.residual)+" mGal"}</dd></div>
          <div><dt>{t("Fit standard deviation","Desviación estándar de ajuste")}</dt><dd>{fmt(station.sigma)} mGal</dd></div>
          <div><dt>{t("Holdout RMSE","RMSE retenido")}</dt><dd>{typeof view.holdout.rmse_mgal==="number"?fmt(view.holdout.rmse_mgal)+" mGal":"–"}</dd></div></dl>
          <p>{t("Conditional uncertainty excludes geometry, model selection and geological uncertainty. Equivalent-source coefficients do not represent density.","La incertidumbre condicional excluye geometría, selección del modelo e incertidumbre geológica. Los coeficientes no representan densidad.")}</p>
          <p>SHA-256 <code>{view.resultSha}</code></p>
        </section>
      </>}
    </main>
  </div>;
}
