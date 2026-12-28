import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { formatForCurrentLocale } from "../lib/number-format";
import { waveformReview, type TimeBand } from "../lib/waveform-review";
import { responseBin, waveformResponse } from "../lib/waveform-response";
import { waveformPair } from "../lib/waveform-pair";
import { ApiClient } from "../api/client";
import { LifecycleApi } from "../api/lifecycle";
import type { RawAsset } from "../api/contracts";
import { WaveformApi, WAVEFORM_METHOD, verifyWaveformZip, decodeWaveformArray, type WaveformReceipt, type WaveformDataset, type WaveformJob, type WaveformResult } from "../api/waveform";
import { processingProblem } from "./ProjectProcessingWorkbench";
import { MethodEligibilityNote } from "./MethodEligibilityNote";
import type { MethodEligibility } from "../api/processing-contracts";

export function WaveformTrace({x,y,unit,title,cursor,onCursor,axis="t [s]",bands=[]}:{x:number[];y:number[];unit:string;title:string;cursor:number;onCursor:(value:number)=>void;axis?:string;bands?:TimeBand[]}){
  const svg=useRef<SVGSVGElement|null>(null),[size,setSize]=useState({width:650,height:310});
  useEffect(()=>{const element=svg.current;if(!element)return;const measure=()=>{const box=element.getBoundingClientRect();const next={width:Math.max(280,box.width),height:Math.max(220,box.height)};setSize(old=>old.width===next.width&&old.height===next.height?old:next);};measure();const observer=new ResizeObserver(measure);observer.observe(element);return()=>observer.disconnect();},[x.length,y.length]);
  if(x.length!==y.length||!x.length)return <p>{title} · n/a</p>;
  let lo=Infinity,hi=-Infinity;for(const v of y){lo=Math.min(lo,v);hi=Math.max(hi,v);}const span=hi-lo||1,x0=x[0],dx=x[x.length-1]-x0||1;
  const left=64,right=size.width-20,top=24,bottom=size.height-44,plotWidth=right-left,plotHeight=bottom-top;
  // Rendering extrema preserves narrow peaks; science and exported arrays are
  // never decimated or altered. Shared cursor is relative to the same time axis.
  const points:string[]=[];const stride=Math.max(1,Math.ceil(y.length/Math.floor(plotWidth)));
  for(let i=0;i<y.length;i+=stride){let min=i,max=i;for(let j=i;j<Math.min(i+stride,y.length);j++){if(y[j]<y[min])min=j;if(y[j]>y[max])max=j;}for(const j of [...new Set([min,max])].sort((a,b)=>a-b))points.push(`${left+(x[j]-x0)/dx*plotWidth},${bottom-(y[j]-lo)/span*plotHeight}`);}
  return <figure className="waveform-trace processing-plot"><figcaption>{title} · {unit}</figcaption><svg ref={svg} viewBox={`0 0 ${size.width} ${size.height}`} role="img" tabIndex={0} aria-label={`${title}; ${axis}; ${unit}`} onKeyDown={e=>{let next=cursor;const step=x.length>1?dx/(x.length-1):1;if(e.key==="ArrowLeft")next-=step;else if(e.key==="ArrowRight")next+=step;else if(e.key==="Home")next=x0;else if(e.key==="End")next=x0+dx;else return;e.preventDefault();onCursor(Math.max(x0,Math.min(x0+dx,next)));}} onPointerMove={e=>{const r=e.currentTarget.getBoundingClientRect();onCursor(x0+Math.max(0,Math.min(1,((e.clientX-r.left)/r.width*size.width-left)/plotWidth))*dx);}}>
    {bands.map((band,i)=>{const a=Math.max(x0,band.start),b=Math.min(x0+dx,band.end);return b>a?<rect key={i} x={left+(a-x0)/dx*plotWidth} y={top} width={(b-a)/dx*plotWidth} height={plotHeight} fill={band.kind==="edge"?"currentColor":"var(--color-accent)"} opacity={band.kind==="edge"?0.13:0.22}/>:null;})}
    <path d={`M${left} ${top}V${bottom}H${right}`} fill="none" stroke="currentColor"/><polyline points={points.join(" ")} fill="none" stroke="var(--color-accent)" strokeWidth="1.2"/>
    {cursor>=x0&&cursor<=x0+dx&&<path d={`M${left+(cursor-x0)/dx*plotWidth} ${top}V${bottom}`} stroke="currentColor" strokeDasharray="3 3"/>}
    <text x="4" y={top+9} fill="currentColor">{hi.toPrecision(3)}</text><text x="4" y={bottom} fill="currentColor">{lo.toPrecision(3)}</text><text x={left} y={bottom+20} fill="currentColor">{x0.toPrecision(3)}</text><text x={right} y={bottom+20} textAnchor="end" fill="currentColor">{(x0+dx).toPrecision(3)}</text><text x={(left+right)/2} y={size.height-5} textAnchor="middle" fill="currentColor">{axis}</text>
  </svg></figure>;
}

export function WaveformResponseReview({arrays,responseUnit,inverseUnit,es}:{arrays:Record<string,number[]>;responseUnit:string;inverseUnit:string;es:boolean}) {
  const t=(en:string,sp:string)=>es?sp:en;
  const [metric,setMetric]=useState<"gain"|"inverseGain"|"weight">("gain"),[bin,setBin]=useState(0);
  const response=useMemo(()=>{try{return waveformResponse(arrays);}catch{return null;}},[arrays]);
  const chart=useMemo(()=>response?{x:response.map(p=>p.frequency),y:response.map(p=>p[metric])}:null,[response,metric]);
  if(!response||!chart)return <p role="alert">{t("Response review unavailable: incomplete or inconsistent arrays.","Revisión de respuesta no disponible: matrices incompletas o incoherentes.")}</p>;
  const selected=Math.min(bin,response.length-1),point=response[selected];
  const label=metric==="gain"?t("Response magnitude","Magnitud de respuesta"):metric==="inverseGain"?t("Inverse magnitude","Magnitud inversa"):t("Prefilter weight","Peso del prefiltro");
  const unit=metric==="gain"?responseUnit:metric==="inverseGain"?inverseUnit:"1";
  const number=(v:number)=>v.toExponential(4);
  const angle=(v:number|null)=>v===null?t("undefined at zero magnitude","indefinida en magnitud cero"):`${number(v)}°`;
  return <section aria-label={t("Instrument response review","Revisión de respuesta instrumental")}>
    <p>{t("The inverse includes the recorded water-level treatment. The separate prefilter weight multiplies it during correction. Phases are principal angles in degrees and are undefined at zero magnitude.","La inversa incluye el tratamiento de nivel de agua registrado. El peso del prefiltro se multiplica por separado durante la corrección. Las fases son ángulos principales en grados y no están definidas en magnitud cero.")}</p>
    <label>{t("Response quantity","Magnitud de respuesta")} <select value={metric} onChange={e=>setMetric(e.target.value as typeof metric)}>
      <option value="gain">{t("Response magnitude","Magnitud de respuesta")}</option><option value="inverseGain">{t("Inverse magnitude","Magnitud inversa")}</option><option value="weight">{t("Prefilter weight","Peso del prefiltro")}</option>
    </select></label>
    <label>{t("Frequency bin","Bin de frecuencia")} <input type="range" min={0} max={response.length-1} step={1} value={selected} onChange={e=>setBin(Number(e.target.value))}/></label>
    <p role="status">{number(point.frequency)} Hz · |H| {number(point.gain)} {responseUnit} · ∠H {angle(point.phase)} · |H⁻¹| {number(point.inverseGain)} {inverseUnit} · ∠H⁻¹ {angle(point.inversePhase)} · {t("Weight","Peso")} {number(point.weight)}</p>
    <WaveformTrace x={chart.x} y={chart.y} unit={unit} title={label} axis="f [Hz]" cursor={point.frequency} onCursor={f=>setBin(responseBin(response,f))}/>
  </section>;
}

export function WaveformProjectWorkbench({projectId,es,onManage,onCurated,methodNavigation}:{projectId:string;es:boolean;onManage:()=>void;onCurated:()=>void;methodNavigation?:ReactNode}){
  const t=(en:string,sp:string)=>es?sp:en;
  const clients=useMemo(()=>{const api=new ApiClient(typeof window==="undefined"?"http://127.0.0.1":window.location.origin);return {wave:new WaveformApi(api),life:new LifecycleApi(api)};},[]);
  const [assets,setAssets]=useState<RawAsset[]>([]),[receipts,setReceipts]=useState<WaveformReceipt[]>([]),[jobs,setJobs]=useState<WaveformJob[]>([]);
  const [datasetId,setDatasetId]=useState(""),[assetId,setAssetId]=useState(""),[jobId,setJobId]=useState(""),[request,setRequest]=useState("");
  const [dataset,setDataset]=useState<WaveformDataset|null>(null),[methods,setMethods]=useState<MethodEligibility|null>(null),[result,setResult]=useState<WaveformResult|null>(null),[files,setFiles]=useState<Record<string,Uint8Array>|null>(null);
  const [controlsOpen,setControlsOpen]=useState(false),[busy,setBusy]=useState(false),[ready,setReady]=useState(false),[error,setError]=useState(""),[revision,setRevision]=useState(0),[channel,setChannel]=useState(0),[cursor,setCursor]=useState(0);
  const [selectedCandidate,setSelectedCandidate]=useState(-1);
  const [responseOpen,setResponseOpen]=useState(false);
  const action=useRef<AbortController|null>(null);
  const pair=waveformPair(assets,projectId,assetId);
  const receipt=receipts.find(r=>r.dataset_id===datasetId),history=jobs.filter(j=>j.dataset_id===datasetId),job=history.find(j=>j.job_id===jobId);
  useEffect(()=>{setChannel(0);setCursor(0);setSelectedCandidate(-1);},[datasetId,jobId]);
  useEffect(()=>{setSelectedCandidate(-1);},[channel]);
  useEffect(()=>{setResponseOpen(false);},[datasetId,jobId,channel]);
  const active=jobs.some(j=>["queued","running"].includes(j.state));
  useEffect(()=>{const c=new AbortController();setReady(false);setError("");setAssets([]);setReceipts([]);setJobs([]);setDataset(null);setMethods(null);setResult(null);setFiles(null);
    void (async()=>{const session=await clients.life.session(c.signal);if(!session.account)throw new Error(t("Sign in through Projects to load private data.","Inicie sesión en Proyectos para cargar datos privados."));if(!(await clients.life.projects(c.signal)).some(p=>p.id===projectId))throw new Error("Owned project not found");const [raw,rows,history]=await Promise.all([clients.life.assets(projectId,c.signal),clients.wave.datasets(projectId,c.signal),clients.wave.jobs(projectId,c.signal)]);if(c.signal.aborted)return;setAssets(raw);setReceipts(rows.filter((r):r is WaveformReceipt=>r.modality==="waveform_counts_response"));setJobs(history.filter((j):j is WaveformJob=>j.method_id===WAVEFORM_METHOD));setReady(true);})().catch(e=>{if(!c.signal.aborted)setError(processingProblem(e,es));});return()=>{c.abort();action.current?.abort();};
  },[clients,projectId,es,revision]);
  useEffect(()=>{setDataset(null);setMethods(null);setResult(null);setFiles(null);if(!ready||!receipt)return;const c=new AbortController();void Promise.all([clients.wave.waveformDataset(projectId,receipt,c.signal),clients.wave.methods(projectId,receipt.dataset_id,c.signal)]).then(([d,m])=>{if(!c.signal.aborted){setDataset(d);setMethods(m);}}).catch(e=>{if(!c.signal.aborted)setError(processingProblem(e,es));});return()=>c.abort();},[clients,projectId,ready,receipt,es]);
  useEffect(()=>{if(!ready||!active)return;const c=new AbortController();const timer=setInterval(()=>{void clients.wave.jobs(projectId,c.signal).then(rows=>{if(!c.signal.aborted)setJobs(rows.filter((j):j is WaveformJob=>j.method_id===WAVEFORM_METHOD));}).catch(e=>{if(!c.signal.aborted)setError(processingProblem(e,es));});},1000);return()=>{c.abort();clearInterval(timer);};},[clients,projectId,ready,active,es]);
  useEffect(()=>{setResult(null);setFiles(null);if(!dataset||!job||job.state!=="succeeded")return;const c=new AbortController();void clients.wave.waveformResult(projectId,job,dataset,c.signal).then(r=>{if(!c.signal.aborted)setResult(r);}).catch(e=>{if(!c.signal.aborted)setError(processingProblem(e,es));});return()=>c.abort();},[clients,projectId,dataset,job,es]);
  async function act(fn:(signal:AbortSignal)=>Promise<void>){action.current?.abort();const c=new AbortController();action.current=c;setBusy(true);setError("");try{await fn(c.signal);}catch(e){if(!c.signal.aborted)setError(processingProblem(e,es));}finally{if(!c.signal.aborted)setBusy(false);}}
  const stateLabel=(state:WaveformJob["state"])=>({queued:t("Queued","En cola"),running:t("Running","En ejecución"),succeeded:t("Succeeded","Finalizado"),failed:t("Failed","Fallido"),cancelled:t("Cancelled","Cancelado")})[state];
  const enabled=methods?.methods.some(m=>m.method_id===WAVEFORM_METHOD)??false;
  const descriptors=result?.calculation.array_descriptors.filter(d=>d.channel_index===channel)??[];
  const arrays=useMemo(()=>{const values:Record<string,number[]>={};if(files)for(const d of descriptors)values[d.name]=decodeWaveformArray(files[`c0${d.channel_index}-${d.name}.bin`],d);return values;},[files,result,channel]);
  const channelMetadata=result?.calculation.channels[channel];
  const review=useMemo(()=>{if(!files||!result||!channelMetadata||!arrays.edge_valid)return null;
    try{return {data:waveformReview(result.calculation.candidates,channel,channelMetadata.sample_rate_hz,arrays.edge_valid),error:false};}
    catch{return {data:null,error:true};}
  },[files,result,channelMetadata,channel,arrays]);
  const candidate=review?.data?.rows[selectedCandidate];
  const bands:TimeBand[]=review?.data?[...review.data.edges,...(candidate&&channelMetadata?[{start:candidate.on/channelMetadata.sample_rate_hz,end:candidate.end/channelMetadata.sample_rate_hz,kind:"candidate" as const}]:[])]:[];
  function xFor(name:string,values:number[]){if(name.endsWith("psd"))return arrays.psd_frequency_hz??[];const rate=channelMetadata?.sample_rate_hz??1;const start=name==="counts"&&dataset?(Number(channelMetadata?.start_us)/1e6-Date.parse(String(dataset.request.conditioning_start_utc))/1000):0;return values.map((_,i)=>start+i/rate);}
  return <div className="page-body wide workbench processing-workbench" data-testid="waveform-project"><aside className={`instrument-sidebar processing-sidebar ${controlsOpen?"expanded":""}`}>
    {methodNavigation}
    <div className="instrument-brand"><h1>{t("Own waveform processing","Procesamiento de ondas propias")}</h1></div><p className="processing-scope">{t("MiniSEED + exact owned StationXML. Structural indexing is not physical QC.","MiniSEED + StationXML propio exacto. El índice estructural no es QC físico.")}</p>
    <button className="btn" onClick={onManage}>{t("Projects · upload originals","Proyectos · cargar originales")}</button><button className="btn" onClick={onCurated}>{t("Curated cases","Casos curados")}</button>
    <button className="btn mobile-controls-toggle" aria-expanded={controlsOpen} onClick={()=>setControlsOpen(!controlsOpen)}>{t("Processing controls","Controles de procesamiento")}</button><div className="processing-controls">
    {error&&<p role="alert" className="project-error">{error}</p>}
    <label className="select-control">{t("Stored MiniSEED","MiniSEED almacenado")}<select className="select" value={assetId} disabled={!ready||busy} onChange={e=>setAssetId(e.target.value)}><option value="">{t("Select original","Seleccionar original")}</option>{assets.filter(a=>a.detected_format==="miniseed"&&a.project_id===projectId).map(a=><option key={a.asset_id} value={a.asset_id}>{a.original_filename}</option>)}</select></label>
    {assetId&&(pair?<div className="project-note" role="status">
      <p>{t("Immutable upload companion","Asociado inmutable de carga")}: {pair.response.original_filename}</p>
      <details><summary>{t("Original pair identities","Identidades del par original")}</summary>
        {[pair.waveform,pair.response].map(a=><p key={a.asset_id}>{a.original_filename} · {a.asset_id} · SHA-256 <code>{a.sha256}</code> · {a.byte_count} B</p>)}
      </details>
    </div>:<p role="alert">{t("The declared StationXML companion or its source attestation is unavailable or outside the waveform limits. Check the original uploads in Projects.","El StationXML asociado o su declaración de origen no está disponible o supera los límites. Revise las cargas originales en Proyectos.")}</p>)}
    <label className="select-control">{t("Explicit scientific request JSON","Solicitud científica JSON explícita")}<textarea className="select" aria-label={t("Scientific request JSON","Solicitud científica JSON")} value={request} onChange={e=>setRequest(e.target.value)} rows={10} maxLength={65536}/></label>
    <label>{t("Load request file","Cargar archivo de solicitud")}<input type="file" accept=".json,application/json" disabled={busy} onChange={e=>{const file=e.target.files?.[0];if(file)void act(async()=>{if(file.size>65536)throw new Error(t("Request exceeds 64 KiB","Solicitud supera 64 KiB"));setRequest(await file.text());});}}/></label>
    <button className="btn" disabled={!ready||busy||!pair||!request.trim()} onClick={()=>void act(async signal=>{const r=await clients.wave.index(projectId,assetId,JSON.parse(request),signal);if(signal.aborted)return;setReceipts(rows=>[...rows,r]);setDatasetId(r.dataset_id);setJobId("");})}>{t("Index exact pair and request","Indexar par y solicitud exactos")}</button>
    <label className="select-control">{t("Immutable dataset","Conjunto inmutable")}<select className="select" value={datasetId} disabled={busy} onChange={e=>{setDatasetId(e.target.value);setJobId("");}}><option value="">{t("Select dataset","Seleccionar conjunto")}</option>{receipts.map(r=><option key={r.dataset_id} value={r.dataset_id}>{r.dataset_id.slice(0,8)} · {r.row_count} {t("samples","muestras")}</option>)}</select></label>
    {methods?.unavailable.map(m=><MethodEligibilityNote key={m.method_id} methodId={m.method_id} lane={m.lane} reason={m.reason} reasonFields={m.reason_fields} es={es}/>) }
    {methods?.methods.map(m=><p key={m.method_id} className="project-note" role="status"><code>{m.method_id}</code> · {t("API eligible", "Elegible en API")} · {m.lane} · {m.scope}</p>)}
    <button className="btn" disabled={!dataset||!receipt||!enabled||active||busy} onClick={()=>void act(async signal=>{if(!receipt||!dataset)return;const j=await clients.wave.submitWaveform(projectId,receipt,dataset,signal);if(signal.aborted)return;setJobs(rows=>[...rows,j]);setJobId(j.job_id);})}>{t("Run full processing","Ejecutar procesamiento completo")}</button>
    <label className="select-control">{t("Job history","Historial de trabajos")}<select className="select" value={jobId} onChange={e=>setJobId(e.target.value)}><option value="">{t("Select job","Seleccionar trabajo")}</option>{history.map(j=><option key={j.job_id} value={j.job_id}>{j.job_id.slice(0,8)} · {stateLabel(j.state)}</option>)}</select></label>
    {job&&<><p role="status">{stateLabel(job.state)} {job.error?.code}</p><button className="btn" disabled={busy||!["queued","running"].includes(job.state)||job.cancel_requested} onClick={()=>void act(async signal=>{const j=await clients.wave.cancel(projectId,job.job_id,signal);if(!signal.aborted&&j.method_id===WAVEFORM_METHOD)setJobs(rows=>rows.map(row=>row.job_id===j.job_id?j:row));})}>{t("Cancel job","Cancelar trabajo")}</button><details><summary>{t("Submitted parameters and limits","Parámetros enviados y límites")}</summary><pre>{JSON.stringify(job.request.scientific_request,null,2)}</pre><p>{job.preflight.memory_limit_bytes/1048576} MiB · {job.preflight.scratch_limit_bytes} bytes · {job.preflight.wall_limit_seconds} s</p></details></>}
    <button className="btn" disabled={busy} onClick={()=>setRevision(v=>v+1)}>{t("Reload project","Recargar proyecto")}</button>
  </div></aside><section className="instrument-main processing-main"><h2>M08 · {t("QC, response, filter, PSD and unlabelled arrivals","QC, respuesta, filtro, PSD y llegadas sin etiquetas")}</h2>
    {result&&job&&<><p>{result.scientific_status} · {result.calculation.qc.reasons.join(", ")}</p><p>{t("Job committed-memory peak, not RSS","Memoria comprometida máxima, no RSS")}: {formatForCurrentLocale(result.resources.peak_memory_bytes/1048576, { minimumFractionDigits: 1, maximumFractionDigits: 1 })} MiB · CPU {formatForCurrentLocale(result.resources.cpu_ns/1e9, { minimumFractionDigits: 3, maximumFractionDigits: 3 })} s</p>
      <button className="btn" disabled={busy} onClick={()=>void act(async signal=>{const blob=await clients.wave.waveformExport(projectId,job,result,signal);const decoded=await verifyWaveformZip(blob,result);if(signal.aborted)return;setFiles(decoded);const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=`waveform-${job.job_id}.zip`;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);})}>{t("Verify, plot and export all arrays","Verificar, graficar y exportar todas las matrices")}</button>
      <label>{t("Reopen saved ZIP against this successful job","Reabrir ZIP guardado contra este trabajo exitoso")}<input type="file" accept=".zip,application/zip" disabled={busy} onChange={e=>{const f=e.target.files?.[0];if(f)void act(async signal=>{setFiles(null);const decoded=await verifyWaveformZip(f,result);if(!signal.aborted)setFiles(decoded);});}}/></label>
      <label>{t("Measured channel","Canal medido")}<select value={channel} onChange={e=>setChannel(Number(e.target.value))}>{result.calculation.channels.map((_,i)=><option key={i} value={i}>c0{i} · {String((dataset?.request.channels as {channel:string}[]|undefined)?.[i]?.channel??"")}</option>)}</select></label>
      <p>{t("Shared time cursor relative to conditioning start","Cursor temporal compartido desde inicio de acondicionamiento")}: {formatForCurrentLocale(cursor, { minimumFractionDigits: 3, maximumFractionDigits: 3 })} s</p>
      {review?.error&&<p role="alert">{t("Candidate review unavailable: inconsistent sample grid or intervals.","Revisión no disponible: matriz temporal o intervalos incoherentes.")}</p>}
      {review?.data&&channelMetadata&&<section aria-label={t("Arrival candidate review","Revisión de candidatos de llegada")}>
        <h3>{t("Unlabelled arrival candidates","Candidatos de llegada sin etiquetas")}</h3>
        <p>{t("Shaded grey regions are invalid filter edges. The accent band marks the selected candidate on time traces.","Las regiones grises son bordes inválidos del filtro. La banda de color marca el candidato seleccionado en las trazas temporales.")}</p>
        {review.data.rows.length===0?<p>{t("No candidates on this channel.","Sin candidatos en este canal.")}</p>:<>
          <label>{t("Candidate interval","Intervalo candidato")} <select value={selectedCandidate} onChange={e=>{const i=Number(e.target.value);setSelectedCandidate(i);const row=review.data?.rows[i];if(row)setCursor(row.on/channelMetadata.sample_rate_hz);}}>
            <option value={-1}>{t("Select candidate","Seleccionar candidato")}</option>
            {review.data.rows.map((r,i)=><option key={i} value={i}>{i+1} · {r.utc}</option>)}
          </select></label>
          {candidate&&<p role="status">{t("Onset","Inicio")} {formatForCurrentLocale(candidate.on/channelMetadata.sample_rate_hz,{maximumFractionDigits:3})} s · {t("Peak","Máximo")} {formatForCurrentLocale(candidate.peak/channelMetadata.sample_rate_hz,{maximumFractionDigits:3})} s · {t("End (exclusive)","Fin (exclusivo)")} {formatForCurrentLocale(candidate.end/channelMetadata.sample_rate_hz,{maximumFractionDigits:3})} s · STA/LTA {formatForCurrentLocale(candidate.ratio,{maximumFractionDigits:3})}
            {(candidate.truncatedStart||candidate.truncatedEnd)&&` · ${t("Truncated at analysis boundary","Truncado en límite de análisis")}`}</p>}
        </>}
        <p>{t("Phase and timing uncertainty are unassigned.","La fase y la incertidumbre temporal no están asignadas.")}</p>
      </section>}
      {files&&descriptors.some(d=>d.name==="response_frequency_hz")&&<details key={`${job.job_id}-${channel}`} onToggle={e=>setResponseOpen(e.currentTarget.open)}>
        <summary>{t("Inspect instrument response and prefilter","Inspeccionar respuesta instrumental y prefiltro")}</summary>
        {responseOpen&&<WaveformResponseReview key={`${job.job_id}-${channel}`} arrays={arrays} es={es}
          responseUnit={descriptors.find(d=>d.name==="response_real")?.unit??"n/a"}
          inverseUnit={descriptors.find(d=>d.name==="inverse_real")?.unit??"n/a"}/>}
      </details>}
      {files&&descriptors.filter(d=>["counts","physical_native","filtered_native","characteristic","counts_psd","physical_psd","filtered_psd"].includes(d.name)).map(d=><WaveformTrace key={d.name} x={xFor(d.name,arrays[d.name])} y={arrays[d.name]} unit={d.unit} title={d.name} axis={d.name.endsWith("psd")?"f [Hz]":"t [s]"} cursor={d.name.endsWith("psd")?-1:cursor} bands={["physical_native","filtered_native","characteristic"].includes(d.name)?bands:[]} onCursor={d.name.endsWith("psd")?()=>{}:setCursor}/>)}
      <details><summary>{t("QC, edge masks, response and pick provenance","QC, máscaras de borde, respuesta y procedencia de llegadas")}</summary><pre>{JSON.stringify(result.calculation,null,2)}</pre></details>
    </>}
    <p>{t("No P/S reassignment, catalogue tuning or invented uncertainty. Offline zero-phase filtering is acausal. These results do not establish subsurface truth or host acceptance.","Sin reasignación P/S, ajuste al catálogo ni incertidumbre inventada. El filtro offline de fase cero es acausal. Estos resultados no establecen verdad del subsuelo ni aceptación del host.")}</p>
  </section></div>;
}
