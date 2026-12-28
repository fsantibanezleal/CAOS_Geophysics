import { useEffect, useMemo, useState } from "react";
import { appBase, color } from "../science";
import { gravityRepeatTrend } from "../science/gravity-repeat-trend";

type Measurement={id:number;station:string;latitude_nad83:number;longitude_nad83:number;elevation_navd88_m:number;transfer_cm:number;time_utc:string;gravity_mgal:number;sigma_mgal:number;setup_cm:number;gradient_microgal_cm:number;scatter_microgal:number;sets:number};
type Group={station:string;measurement_ids:number[];range_mgal:number;median_sigma_mgal:number;delta_from_first_mgal:number[]};
type Survey={schema:string;source:string;service:string;rights:string;analysis_sha256:string;records:Measurement[];repeat:Group[]};
const pin="7fedf6e6f3074134d2785dadc87ab8c26939acdcb2be3b569931f0da297a75d2";

export function UsgsGravityWorkbench({es,onCurated}:{es:boolean;onCurated:()=>void}) {
  const t=(en:string,sp:string)=>es?sp:en, fmt=(v:number,n=3)=>v.toLocaleString(es?"es-CL":"en-US",{maximumFractionDigits:n});
  const [data,setData]=useState<Survey|null>(null), [error,setError]=useState(""), [group,setGroup]=useState(0), [selected,setSelected]=useState(0);
  const [quantity,setQuantity]=useState<"range"|"sigma">("range");
  const [series,setSeries]=useState<"change"|"residual">("change");
  useEffect(()=>{const abort=new AbortController();void(async()=>{
    try{const r=await fetch(appBase+"data/field/usgs-sgp/browser.json",{signal:abort.signal});if(!r.ok)throw new Error("USGS data unavailable.");
      const bytes=await r.arrayBuffer(), hash=[...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(v=>v.toString(16).padStart(2,"0")).join("");
      if(hash!==pin)throw new Error("USGS data hash mismatch.");
      const parsed=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes)) as Survey;
      if(parsed.schema!=="usgs-sgp-view-1"||parsed.records.length!==2226||parsed.repeat.length!==256)throw new Error("USGS data schema mismatch.");
      if(!abort.signal.aborted)setData(parsed);
    }catch(e){if(!abort.signal.aborted)setError(e instanceof Error?e.message:String(e));}
  })();return()=>abort.abort();},[]);
  const byId=useMemo(()=>new Map(data?.records.map(r=>[r.id,r])??[]),[data]);
  const current=data?.repeat[group], records=current?.measurement_ids.map(id=>byId.get(id)!)??[], record=records[selected];
  const bounds=useMemo(()=>{
    const g=data?.repeat??[], lon=g.map(s=>byId.get(s.measurement_ids[0])!.longitude_nad83), lat=g.map(s=>byId.get(s.measurement_ids[0])!.latitude_nad83);
    return {w:Math.min(...lon),e:Math.max(...lon),s:Math.min(...lat),n:Math.max(...lat)};
  },[data,byId]);
  const mapX=(v:number)=>75+(v-bounds.w)/Math.max(1e-9,bounds.e-bounds.w)*620;
  const mapY=(v:number)=>340-(v-bounds.s)/Math.max(1e-9,bounds.n-bounds.s)*300;
  const magnitudes=(data?.repeat??[]).map(g=>quantity==="range"?g.range_mgal:g.median_sigma_mgal), max=Math.max(1e-9,...magnitudes);
  const times=records.map(r=>Date.parse(r.time_utc)), start=Math.min(...times), end=Math.max(...times);
  const trend=gravityRepeatTrend(records), activeSeries=series==="residual"&&trend?"residual":"change";
  const deviations=activeSeries==="residual"&&trend?trend.residuals:current?.delta_from_first_mgal??[];
  const extent=Math.max(0.001,...deviations.map((v,i)=>Math.abs(v)+records[i].sigma_mgal),...(activeSeries==="change"&&trend?trend.fitted.map(Math.abs):[]))*1.1;
  const tx=(v:number)=>80+610*(v-start)/Math.max(1,end-start), ty=(v:number)=>170-130*v/extent;
  return <div className="page-body wide workbench processing-workbench"><aside className="instrument-sidebar processing-sidebar">
    <nav className="processing-actions"><button className="btn" onClick={onCurated}>{t("Return to experiments","Volver a experimentos")}</button></nav>
    <div className="instrument-brand"><span className="instrument-kicker">M01 · USGS</span><h1>{t("Absolute gravity repeats","Repeticiones de gravedad absoluta")}</h1></div>
    <label className="select-control"><span>{t("Map quantity","Magnitud del mapa")}</span><select className="select" value={quantity} onChange={e=>setQuantity(e.target.value as typeof quantity)}><option value="range">{t("Repeat range","Rango de repetición")}</option><option value="sigma">{t("Median measurement SD","Desv. estándar mediana")}</option></select></label>
    {data&&<label className="select-control"><span>{t("Station and height group","Grupo de estación y altura")}</span><select className="select" value={group} onChange={e=>{setGroup(Number(e.target.value));setSelected(0);}}>{data.repeat.map((g,i)=><option key={i} value={i}>{g.station} · {byId.get(g.measurement_ids[0])!.transfer_cm} cm</option>)}</select></label>}
    <p className="project-note"><a href="https://doi.org/10.5066/P984HN6J">USGS · CC0 1.0</a></p>
  </aside><main>{error&&<p role="alert">{error}</p>}{!data&&!error&&<p role="status">{t("Loading measurements…","Cargando mediciones…")}</p>}
    {data&&current&&record&&<><p>{fmt(data.records.length,0)} {t("measurements","mediciones")} · {fmt(data.repeat.length,0)} {t("repeated location and height groups","grupos repetidos de posición y altura")}</p>
      <figure className="processing-plot"><figcaption>{t("Repeated stations","Estaciones repetidas")} · {t("mGal","mGal")}</figcaption>
        <svg viewBox="0 0 720 400" role="img" aria-label={t("USGS repeat station map","Mapa de estaciones repetidas USGS")}>
          <path d="M75 25V340H695" fill="none" stroke="currentColor"/>
          {data.repeat.map((g,i)=>{const r=byId.get(g.measurement_ids[0])!;return <circle key={i} cx={mapX(r.longitude_nad83)} cy={mapY(r.latitude_nad83)} r={i===group?7:3.5} fill={color(magnitudes[i],[0,max],"field")} stroke={i===group?"currentColor":"none"} onClick={()=>{setGroup(i);setSelected(0);}}><title>{g.station} · {fmt(magnitudes[i])} mGal</title></circle>;})}
          <text x="385" y="390" textAnchor="middle" fill="currentColor">NAD83 longitude [°]</text><text transform="translate(18 185) rotate(-90)" textAnchor="middle" fill="currentColor">NAD83 latitude [°]</text>
          {[0,.5,1].map(f=><g key={f} fill="currentColor" fontSize="12"><text x={mapX(bounds.w+f*(bounds.e-bounds.w))} y="357" textAnchor="middle">{fmt(bounds.w+f*(bounds.e-bounds.w),1)}</text><text x="68" y={mapY(bounds.s+f*(bounds.n-bounds.s))+4} textAnchor="end">{fmt(bounds.s+f*(bounds.n-bounds.s),1)}</text></g>)}
        </svg><p>{t("Colour range","Rango de color")} · 0–{fmt(max)} mGal</p></figure>
      <label className="select-control"><span>{t("Time series","Serie temporal")}</span><select className="select" value={activeSeries} onChange={e=>setSeries(e.target.value as typeof series)}><option value="change">{t("Change and weighted fit","Cambio y ajuste ponderado")}</option><option value="residual" disabled={!trend}>{t("Fit residuals","Residuos del ajuste")}</option></select></label>
      <figure className="processing-plot"><figcaption>{current.station} · {activeSeries==="residual"?t("Residuals of weighted fit","Residuos del ajuste ponderado"):t("Change from first measurement","Cambio desde la primera medición")}</figcaption>
        <svg viewBox="0 0 720 340" role="img" aria-label={t("Gravity repeat time series","Serie temporal de gravedad")}>
          <path d="M80 30V310H695 M80 170H695" fill="none" stroke="currentColor" opacity="0.6"/>
          <polyline points={records.map((_,i)=>`${tx(times[i])},${ty(deviations[i])}`).join(" ")} fill="none" stroke="currentColor"/>
          {activeSeries==="change"&&trend&&<polyline points={records.map((_,i)=>`${tx(times[i])},${ty(trend.fitted[i])}`).join(" ")} fill="none" stroke="var(--accent, #4b87b4)" strokeWidth="2" strokeDasharray="7 4"/>}
          {records.map((r,i)=><g key={r.id} onClick={()=>setSelected(i)}><line x1={tx(times[i])} x2={tx(times[i])} y1={ty(deviations[i]+r.sigma_mgal)} y2={ty(deviations[i]-r.sigma_mgal)} stroke="currentColor" strokeWidth="2"/><circle cx={tx(times[i])} cy={ty(deviations[i])} r={i===selected?6:3.5} fill="currentColor"><title>{r.time_utc}</title></circle></g>)}
          <text x="385" y="335" textAnchor="middle" fill="currentColor">UTC</text><text transform="translate(18 170) rotate(-90)" textAnchor="middle" fill="currentColor">{activeSeries==="residual"?"r":"Δg"} [mGal]</text>
          <text x="80" y="325" fill="currentColor" fontSize="12">{records[0].time_utc.slice(0,10)}</text><text x="695" y="325" textAnchor="end" fill="currentColor" fontSize="12">{records.at(-1)!.time_utc.slice(0,10)}</text>
          {[-extent,0,extent].map(v=><text key={v} x="70" y={ty(v)+4} textAnchor="end" fill="currentColor" fontSize="12">{fmt(v)}</text>)}
        </svg></figure>
      {trend?<><dl><div><dt>{t("Weighted slope [mGal/year]","Pendiente ponderada [mGal/año]")}</dt><dd>{fmt(trend.slope,6)}</dd></div><div><dt>{t("Conditional slope SD [mGal/year]","Desv. condicional de pendiente [mGal/año]")}</dt><dd>{fmt(trend.conditionalSlopeSigma,6)}</dd></div><div><dt>χ² / {t("degrees of freedom","grados de libertad")}</dt><dd>{fmt(trend.chi2)} / {trend.degreesOfFreedom}</dd></div></dl><p>{t("The dashed line fits an intercept and slope with inverse reported variance weights. The slope SD assumes independent, correctly specified errors. Correlation and systematic changes are not estimated; two occupations leave zero residual degrees of freedom.","La línea discontinua ajusta intercepto y pendiente con pesos de varianza inversa publicada. La desviación de la pendiente supone errores independientes y bien especificados. No se estiman correlación ni cambios sistemáticos. Dos ocupaciones dejan cero grados de libertad residuales.")}</p></>:<p>{t("A slope requires distinct valid observation times and positive uncertainties.","Una pendiente requiere tiempos distintos válidos e incertidumbres positivas.")}</p>}
      <label className="select-control"><span>{t("Measurement","Medición")}</span><select className="select" value={selected} onChange={e=>setSelected(Number(e.target.value))}>{records.map((r,i)=><option key={r.id} value={i}>{r.time_utc}</option>)}</select></label>
      <dl>{[[t("Absolute gravity [mGal]","Gravedad absoluta [mGal]"),record.gravity_mgal],[t("Reported SD [mGal]","Desviación publicada [mGal]"),record.sigma_mgal],
        [t("NAVD88 elevation [m]","Elevación NAVD88 [m]"),record.elevation_navd88_m],[t("Transfer height [cm]","Altura de transferencia [cm]"),record.transfer_cm],
        [t("Vertical gradient [µGal/cm]","Gradiente vertical [µGal/cm]"),record.gradient_microgal_cm],[t("Sets","Conjuntos"),record.sets]].map(([k,v])=><div key={k}><dt>{k}</dt><dd>{fmt(Number(v))}</dd></div>)}</dl>
      <p>{t("Differences may include hydrological change and correlated errors. Error bars show each reported measurement SD, without covariance or a propagated difference SD. NAVD88 elevations and NAD83 positions are retained. No ellipsoidal conversion is inferred.","Las diferencias pueden incluir cambios hidrológicos y errores correlacionados. Las barras muestran la desviación publicada de cada medición, sin covarianza ni propagación de diferencias. Se conservan NAVD88 y NAD83. No se infiere conversión elipsoidal.")}</p>
      <p>SHA-256 <code>{data.analysis_sha256}</code></p></>}
  </main></div>;
}
