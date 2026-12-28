import { useEffect, useRef, useState } from "react";
import type { SourceCovariance, SourceFit, SourceSettings, SourcePrediction } from "../api/gravity-equivalent-sources";
import type { CandidateScore, SelectionSettings } from "../api/gravity-source-selection";
import { color } from "../science";
import { formatNumber } from "../lib/number-format";
import { sha256Bytes, type GravitySourceProvenance } from "../api/gravity-source-bridge";

type DisplayFit = Omit<SourceFit,"predict">;
export function GravityEquivalentWorkbench({es,onCurated,initialFile,initialReference="",handoff,initialHeight,initialCovariance}:{es:boolean;onCurated:()=>void;initialFile?:File;initialReference?:string;handoff?:GravitySourceProvenance;initialHeight?:number;initialCovariance?:SourceCovariance}) {
  const t=(en:string,sp:string)=>es?sp:en;
  const [file,setFile]=useState<File|null>(initialFile??null), [settings,setSettings]=useState({depth:"160",damping:"0.01",radius:"340",spacing:"100",height:String(initialHeight??1000)});
  const [errorModel,setErrorModel]=useState<"independent"|"covariance">(initialCovariance?"covariance":"independent"), [covarianceFile,setCovarianceFile]=useState<File|null>(null);
  const [confirmed,setConfirmed]=useState(false), [reference,setReference]=useState(initialReference), [error,setError]=useState(""), [busy,setBusy]=useState(false);
  const [fit,setFit]=useState<DisplayFit|null>(null), [quantity,setQuantity]=useState<"value"|"sigma">("value"), [selected,setSelected]=useState(0);
  const [height,setHeight]=useState(""), [point,setPoint]=useState({x:"",y:"",z:""}), [prediction,setPrediction]=useState<SourcePrediction|null>(null);
  const [select,setSelect]=useState(false), [selection,setSelection]=useState({depths:"160,360",dampings:"0.01,1",blocks:"4",folds:"3",seed:"42",minCoverage:"0.3"});
  const [scores,setScores]=useState<CandidateScore[]>([]);
  const worker=useRef<Worker|null>(null), identity=useRef("");
  const covarianceSnapshot=useRef<SourceCovariance|null>(null);
  useEffect(()=>()=>worker.current?.terminate(),[]);
  function reset(){worker.current?.terminate();worker.current=null;setBusy(false);setFit(null);setScores([]);setPrediction(null);setError("");}
  async function calculate(){
    reset();
    try {
      if(!file||!file.size||file.size>1024*1024||!confirmed||!reference.trim())throw new Error(t("Provide a CSV, reference and confirmation.","Proporcione CSV, referencia y confirmación."));
      if(Object.values(settings).some(v=>!v.trim()||!Number.isFinite(Number(v))))throw new Error(t("Enter finite settings.","Ingrese valores finitos."));
      const bytes=await file.arrayBuffer();
      const text=new TextDecoder("utf-8",{fatal:true}).decode(bytes);
      let covariance:SourceCovariance|undefined;
      if(errorModel==="covariance"){
        if(file===initialFile&&initialCovariance){
          covariance=initialCovariance;
          if(!handoff?.covariance||await sha256Bytes(new TextEncoder().encode(JSON.stringify(covariance)).buffer)!==handoff.covariance.sha256)
            throw new Error(t("Propagated covariance identity changed.","Cambió la identidad de la covarianza propagada."));
        } else {
          if(!covarianceFile||!covarianceFile.size||covarianceFile.size>2*1024*1024)throw new Error(t("Provide a covariance JSON file up to 2 MiB.","Proporcione un JSON de covarianza de hasta 2 MiB."));
          covariance=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(await covarianceFile.arrayBuffer())) as SourceCovariance;
        }
      }
      covarianceSnapshot.current=covariance??null;
      identity.current=await sha256Bytes(bytes);
      if(handoff && file===initialFile && identity.current!==handoff.correctedCsvSha256)throw new Error(t("Corrected source identity changed.","Cambió la identidad de las estaciones corregidas."));
      const options=Object.fromEntries(Object.entries(settings).map(([k,v])=>[k,Number(v)])) as SourceSettings;
      const list=(s:string)=>s.split(",").map(v=>v.trim()?Number(v):NaN);
      const selectionOptions:SelectionSettings={depths:list(selection.depths),dampings:list(selection.dampings),blocks:Number(selection.blocks),folds:Number(selection.folds),seed:Number(selection.seed),minCoverage:Number(selection.minCoverage)};
      const w=new Worker(new URL("../workers/gravity-equivalent.worker.ts",import.meta.url),{type:"module"});worker.current=w;
      w.onmessage=(e:MessageEvent<{kind?:string;fit?:DisplayFit;prediction?:SourcePrediction;grid?:SourcePrediction[];height?:number;error?:string;scores?:CandidateScore[]}>)=>{
        setBusy(false);if(e.data.scores)setScores(e.data.scores);if(e.data.error){setError(e.data.error);return;}
        if(e.data.kind==="fit"&&e.data.fit){setFit(e.data.fit);setSelected(0);setHeight(String(e.data.fit.settings.height));}
        else if(e.data.kind==="point"&&e.data.prediction)setPrediction(e.data.prediction);
        else if(e.data.kind==="height"&&e.data.grid&&e.data.height!==undefined){const grid=e.data.grid,height=e.data.height;setFit(old=>old?{...old,grid,settings:{...old.settings,height}}:old);}
      };
      w.onerror=()=>{setBusy(false);w.terminate();worker.current=null;setError(t("Calculation worker failed.","Falló el proceso de cálculo."));};
      setBusy(true);w.postMessage({kind:"fit",text,settings:options,covariance,...(select?{selection:selectionOptions}:{})});
    }catch(e){setError(e instanceof Error?e.message:String(e));}
  }
  const fmt=(n:number)=>formatNumber(n,es?"es-CL":"en-US",{maximumFractionDigits:4});
  const values=fit?.grid.map(p=>p[quantity]).filter((v):v is number=>v!==null)??[];
  const range: [number,number]=values.length?[Math.min(...values),Math.max(...values)]:[0,1];
  const xs=fit?.grid.map(p=>p.x)??[], ys=fit?.grid.map(p=>p.y)??[];
  const xmin=Math.min(...xs), xmax=Math.max(...xs), ymin=Math.min(...ys), ymax=Math.max(...ys);
  const scale=fit?Math.min(560/(xmax-xmin+fit.settings.spacing),340/(ymax-ymin+fit.settings.spacing)):1;
  const px=(x:number)=>360+(x-(xmin+xmax)/2)*scale, py=(y:number)=>190-(y-(ymin+ymax)/2)*scale;
  function query(kind:"point"|"height"){
    setError("");setPrediction(null);
    const values=kind==="point"?Object.values(point):[height];
    if(values.some(v=>!v.trim()||!Number.isFinite(Number(v)))){setError(t("Enter finite coordinates and height.","Ingrese coordenadas y altura finitas."));return;}
    if(!worker.current)return;
    setBusy(true);worker.current.postMessage(kind==="point"?{kind,x:Number(point.x),y:Number(point.y),z:Number(point.z)}:{kind,height:Number(height)});
  }
  function exportResult(){
    if(!fit)return;
    const blob=new Blob([JSON.stringify({schema:"gravity-browser-equivalent-1",sourceSha256:identity.current,sourceHandoff:file===initialFile?handoff??null:null,reference,assumptions:"Fixed geometry, diagonal-weight fit; covariance used for conditional propagation; user-declared outer partition",errorModel,covariance: errorModel==="covariance"?covarianceSnapshot.current:null,selection:select?selection:null,scores,fit},null,2)],{type:"application/json"});
    const url=URL.createObjectURL(blob), a=document.createElement("a");a.href=url;a.download="gravity-equivalent-result.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  return <div className="page-body wide workbench processing-workbench"><aside className="instrument-sidebar processing-sidebar">
    <nav className="processing-actions"><button className="btn" onClick={onCurated}>{t("Return to experiments","Volver a experimentos")}</button></nav>
    <div className="instrument-brand"><span className="instrument-kicker">M01 · GRAVITY</span><h1>{t("Equivalent-source calculation","Cálculo de fuentes equivalentes")}</h1></div>
    <div className="processing-controls">
      <label className="select-control"><span>{t("Metric station CSV","CSV de estaciones métricas")}</span><input className="select" type="file" accept=".csv,text/csv" onChange={e=>{reset();setFile(e.target.files?.[0]??null);setErrorModel("independent");setConfirmed(false);}}/></label>
      {file&&<p>{file.name}</p>}
    {handoff&&file===initialFile&&<details><summary>{t("Correction and geometry provenance","Procedencia de corrección y geometría")}</summary>
      <p>{handoff.correctionSource.filename} · <code>{handoff.correctionSource.sha256}</code></p>
      <p>{handoff.correctionSource.citation} · {handoff.correctionSource.instrumentCitation}</p>
      <p>{handoff.geometrySource.filename} · {handoff.geometrySource.metricCrs} · <code>{handoff.geometrySource.sha256}</code></p>
      <p>{handoff.geometrySource.mappingCitation}</p>{handoff.covariance&&<p>{handoff.covariance.citation} · <code>{handoff.covariance.sha256}</code></p>}</details>}
      <label className="select-control"><span>{t("Source and geometry references","Referencias de fuente y geometría")}</span><input className="select" value={reference} onChange={e=>{reset();setReference(e.target.value);}}/></label>
      <label className="select-control"><span>{t("Error model","Modelo de error")}</span><select className="select" value={errorModel} disabled={file===initialFile&&!!initialCovariance} onChange={e=>{reset();setErrorModel(e.target.value as typeof errorModel);}}><option value="independent">{t("Independent station SDs","Desviaciones independientes")}</option><option value="covariance">{t("Supplied covariance","Covarianza suministrada")}</option></select></label>
      {errorModel==="covariance"&&file===initialFile&&initialCovariance?<p>{t("Common plate-density covariance propagated from corrections.","Covarianza de densidad común propagada desde las correcciones.")}</p>:errorModel==="covariance"&&<><label className="select-control"><span>{t("Covariance JSON","JSON de covarianza")}</span><input className="select" type="file" accept=".json,application/json" onChange={e=>{reset();setCovarianceFile(e.target.files?.[0]??null);}}/></label>
        <p>{t("Provide stationIds in CSV order, matrix in mGal² and citation. Marginal variances must match sigma_mgal². Fit weights remain diagonal; the full covariance is used for propagation.","Proporcione stationIds en el orden del CSV, matrix en mGal² y citation. Las varianzas deben coincidir con sigma_mgal². Los pesos del ajuste siguen siendo diagonales y la propagación usa la covarianza completa.")}</p></>}
      {([["depth",t("Source depth [m]","Profundidad de fuente [m]")],["damping",t("Ridge damping","Amortiguamiento ridge")],["radius",t("Coverage radius [m]","Radio de cobertura [m]")],["spacing",t("Grid spacing [m]","Paso de grilla [m]")],["height",t("Continuation height [m]","Altura de continuación [m]")]] as const).map(([key,label])=><label className="select-control" key={key}><span>{label}</span><input className="select" type="number" step="any" value={settings[key]} onChange={e=>{reset();setSettings(s=>({...s,[key]:e.target.value}));}}/></label>)}
      <label><input type="checkbox" checked={select} onChange={e=>{reset();setSelect(e.target.checked);}}/> {t("Select depth and damping by spatial validation","Seleccionar profundidad y amortiguamiento por validación espacial")}</label>
      {select&&([["depths",t("Candidate depths [m], comma separated","Profundidades candidatas [m], separadas por coma")],["dampings",t("Candidate dampings, comma separated","Amortiguamientos candidatos, separados por coma")],["blocks",t("Blocks per axis","Bloques por eje")],["folds",t("Inner folds","Particiones internas")],["seed",t("Spatial split seed","Semilla espacial")],["minCoverage",t("Minimum covered fraction","Fracción mínima cubierta")]] as const).map(([key,label])=><label className="select-control" key={key}><span>{label}</span><input className="select" value={selection[key]} onChange={e=>{reset();setSelection(s=>({...s,[key]:e.target.value}));}}/></label>)}
      <label><input type="checkbox" checked={confirmed} onChange={e=>{reset();setConfirmed(e.target.checked);}}/> {t("Coordinates are metric, gravity is a downward disturbance in mGal, errors are independent SDs or the supplied covariance marginals, and the partition was set before fitting.","Las coordenadas son métricas, la gravedad es una perturbación hacia abajo en mGal, los errores son desviaciones independientes o marginales de la covarianza suministrada y la partición se fijó antes del ajuste.")}</label>
      <button className="btn" disabled={busy||!file||!confirmed||!reference.trim()} onClick={()=>void calculate()}>{t("Fit equivalent sources","Ajustar fuentes equivalentes")}</button>
    </div></aside><main>
    <p>{t("Required station columns","Columnas requeridas")}</p><pre>station_id,easting_m,northing_m,upward_m,disturbance_mgal,sigma_mgal,partition,mask_reason</pre>
    <p className="project-note">{t("Use train, holdout or masked for partition. Only masked rows require a reason. The ridge fit uses training observations only. Optional spatial selection groups training stations into blocks and scores candidates on inner folds. Outer holdout values never select parameters. The native workflow provides additional diagnostics.","Use train, holdout o masked para la partición. Solo las filas enmascaradas requieren motivo. El ajuste ridge usa solo entrenamiento. La selección espacial agrupa estaciones en bloques y evalúa candidatos en particiones internas. Los valores retenidos externos nunca seleccionan parámetros. El flujo local proporciona diagnósticos adicionales.")}</p>
    <details><summary>{t("Equations and assumptions","Ecuaciones y supuestos")}</summary><p>Jᵢⱼ = 1 / ‖rᵢ − rⱼ‖ · A = JS⁻¹ · Q = AᵀWA + λI</p><p>c = S⁻¹Q⁻¹AᵀWd · L = JₜS⁻¹Q⁻¹AᵀW · σ² = diag(LCLᵀ)</p><p>{t("S contains column standard deviations. W uses inverse marginal variances; C uses the supplied covariance or independent station variances. Coverage requires the training hull and distance radius. Coefficients are not density.","S contiene desviaciones de columnas. W usa varianzas marginales inversas; C usa la covarianza suministrada o varianzas independientes. La cobertura requiere envolvente y radio del entrenamiento. Los coeficientes no representan densidad.")}</p></details>
    {error&&<p role="alert">{error}</p>}{busy&&<p role="status">{t("Fitting sources…","Ajustando fuentes…")} <button className="btn" onClick={reset}>{t("Cancel","Cancelar")}</button></p>}
    {scores.length>0&&<section><h2>{t("Spatial candidate scores","Puntuaciones de candidatos espaciales")}</h2><table><thead><tr><th>{t("Depth [m]","Profundidad [m]")}</th><th>λ</th><th>RMSE/σ</th><th>{t("Covered per fold","Cobertura por partición")}</th></tr></thead><tbody>{scores.map((s,i)=><tr key={i}><td>{fmt(s.depth)}</td><td>{fmt(s.damping)}</td><td>{s.score===null?s.reason:fmt(s.score)}</td><td>{s.folds.map(f=>`${f.covered}/${f.total}`).join(" · ")}</td></tr>)}</tbody></table></section>}
    {fit&&<section><h2>{t("Continuation grid","Grilla de continuación")}</h2>
      <label className="select-control"><span>{t("Grid quantity","Magnitud de grilla")}</span><select className="select" value={quantity} onChange={e=>setQuantity(e.target.value as typeof quantity)}><option value="value">{t("Predicted disturbance","Perturbación predicha")}</option><option value="sigma">{t("Conditional SD","Desv. estándar condicional")}</option></select></label>
      <figure className="processing-plot"><figcaption>{fmt(fit.settings.height)} m · mGal</figcaption>
        <svg viewBox="0 0 720 400" role="img" aria-label={t("Metric equivalent-source grid","Grilla métrica de fuentes equivalentes")}>
          {fit.grid.map((p,i)=>p[quantity]===null?null:<rect key={i} x={px(p.x)-fit.settings.spacing*scale/2} y={py(p.y)-fit.settings.spacing*scale/2} width={fit.settings.spacing*scale+0.1} height={fit.settings.spacing*scale+0.1} fill={color(p[quantity]!,range,"field")}/>)}
          {fit.stations.map((s,i)=><circle key={s.id} cx={px(s.x)} cy={py(s.y)} r={selected===i?6:3} fill={s.partition==="holdout"?"white":"currentColor"} stroke="currentColor" onClick={()=>setSelected(i)}><title>{s.id} · {s.partition}</title></circle>)}
          <text x="360" y="395" textAnchor="middle" fill="currentColor">E [m]</text><text x="20" y="20" fill="currentColor">N [m]</text>
        </svg><p>{fmt(xmin)}–{fmt(xmax)} E · {fmt(ymin)}–{fmt(ymax)} N · {fmt(range[0])}–{fmt(range[1])} mGal</p>
      </figure>
      <div className="processing-controls" data-testid="gravity-grid-continuation"><label className="select-control"><span>{t("Continuation height [m]","Altura de continuación [m]")}</span><input className="select" type="number" step="any" value={height} onChange={e=>setHeight(e.target.value)}/></label>
        <button className="btn" disabled={busy} onClick={()=>query("height")}>{t("Continue grid","Continuar grilla")}</button></div>
      <section><h3>{t("Evaluate a coordinate","Evaluar una coordenada")}</h3><div className="processing-controls">
        {([["x",t("Easting [m]","Este [m]")],["y",t("Northing [m]","Norte [m]")],["z",t("Upward [m]","Altura [m]")]] as const).map(([k,label])=><label className="select-control" key={k}><span>{label}</span><input className="select" type="number" step="any" value={point[k]} onChange={e=>{setPrediction(null);setPoint(old=>({...old,[k]:e.target.value}));}}/></label>)}
        <button className="btn" disabled={busy} onClick={()=>query("point")}>{t("Evaluate point","Evaluar punto")}</button></div>
        {prediction&&<p role="status">{prediction.value===null?prediction.reason:`${fmt(prediction.value)} mGal · σ ${fmt(prediction.sigma!)} mGal`} · {t("Nearest training station","Estación de entrenamiento más cercana")} {fmt(prediction.nearest)} m</p>}
      </section>
      <label className="select-control"><span>{t("Station","Estación")}</span><select className="select" value={selected} onChange={e=>setSelected(Number(e.target.value))}>{fit.stations.map((s,i)=><option key={s.id} value={i}>{s.id} · {s.partition}</option>)}</select></label>
      <dl><div><dt>{t("Observed","Observado")}</dt><dd>{fmt(fit.stations[selected].value)} mGal</dd></div><div><dt>{t("Predicted","Predicho")}</dt><dd>{fit.predictions[selected].value===null?fit.predictions[selected].reason:fmt(fit.predictions[selected].value!)+" mGal"}</dd></div>
        <div><dt>{t("Signed residual","Residual con signo")}</dt><dd>{fit.predictions[selected].value===null?"–":fmt(fit.predictions[selected].value!-fit.stations[selected].value)+" mGal"}</dd></div>
        <div><dt>{t("Covered holdout RMSE","RMSE retenido con cobertura")}</dt><dd>{fit.rmse===null?"–":fmt(fit.rmse)+" mGal"} · {fit.coveredHoldout}</dd></div></dl>
      <p>SHA-256 <code>{identity.current}</code></p><button className="btn" onClick={exportResult}>{t("Export result","Exportar resultado")}</button>
    </section>}
  </main></div>;
}
