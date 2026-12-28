import { useEffect, useRef, useState } from "react";
import { correctMagneticField, magneticCorrectionHandoff, MAGNETIC_CORRECTION_COLUMNS } from "../api/magnetic-field-correction";
import { sha256Bytes } from "../api/gravity-source-bridge";
import { correctWithIgrf14, IGRF14_INPUT_COLUMNS } from "../api/igrf14-correction";
import { sharedBaseReference } from "../api/magnetic-shared-reference";
import { magneticCorrectionDeclaration, magneticCorrectionUncertainty, type MagneticInputState } from "../api/magnetic-correction-lineage";

export type MagneticCorrectionHandoff={originalFilename:string; originalSha256:string; reference:string; independent:true; correctedCsvSha256:string; rows:ReturnType<typeof correctMagneticField>; declaration:ReturnType<typeof magneticCorrectionDeclaration>; sharedReference?:ReturnType<typeof sharedBaseReference>|null; mainFieldModel?:ReturnType<typeof correctWithIgrf14>["model"]};

export function MagneticFieldCorrection({es,onHandoff}:{es:boolean;onHandoff:(file:File,receipt:MagneticCorrectionHandoff)=>void}) {
  const t=(en:string,sp:string)=>es?sp:en;
  const [file,setFile]=useState<File|null>(null), [reference,setReference]=useState(""), [confirmed,setConfirmed]=useState(false);
  const [error,setError]=useState(""), [result,setResult]=useState<MagneticCorrectionHandoff|null>(null), [busy,setBusy]=useState(false);
  const [selected,setSelected]=useState(0);
  const [shared,setShared]=useState(false);
  const [mode,setMode]=useState<"supplied"|"igrf">("supplied");
  const [inputState,setInputState]=useState<MagneticInputState>(""), [aligned,setAligned]=useState(false);
  const worker=useRef<Worker|null>(null);
  useEffect(()=>()=>{worker.current?.terminate();worker.current=null;},[]);
  async function calculate(){
    setError("");setResult(null);
    if(!file||!confirmed||!reference.trim())return;
    setBusy(true);
    try {
      const declaration=magneticCorrectionDeclaration(inputState,aligned);
      if(!file.size||file.size>16*1024*1024)throw new Error(t("Choose a CSV up to 16 MiB.","Seleccione un CSV de hasta 16 MiB."));
      const bytes=await file.arrayBuffer(), csv=new TextDecoder("utf-8",{fatal:true}).decode(bytes);
      const job=new Worker(new URL("../workers/magnetic-correction.worker.ts",import.meta.url),{type:"module"});
      worker.current=job;
      const evaluated=await new Promise<{rows:ReturnType<typeof correctMagneticField>;model?:ReturnType<typeof correctWithIgrf14>["model"]}>((resolve,reject)=>{
        job.onmessage=(event:MessageEvent)=>event.data.error?reject(new Error(event.data.error)):resolve(event.data);
        job.onerror=()=>reject(new Error("Magnetic calculation worker failed."));
        job.postMessage({csv,mode,state:inputState,aligned});
      });
      job.terminate();worker.current=null;
      const rows=evaluated.rows;
      const corrected=new File([magneticCorrectionHandoff(rows)],"corrected-magnetic-lines.csv",{type:"text/csv"});
      setSelected(0);setResult({originalFilename:file.name,originalSha256:await sha256Bytes(bytes),reference:reference.trim(),independent:true,
        correctedCsvSha256:await sha256Bytes(await corrected.arrayBuffer()),rows,declaration,mainFieldModel:evaluated?.model});
    }catch(e){setError(e instanceof Error?e.message:String(e));}finally{worker.current?.terminate();worker.current=null;setBusy(false);}
  }
  async function handoff(){
    if(!result)return;
    const file=new File([magneticCorrectionHandoff(result.rows)],"corrected-magnetic-lines.csv",{type:"text/csv"});
    if(await sha256Bytes(await file.arrayBuffer())!==result.correctedCsvSha256){setError("Corrected CSV identity mismatch.");return;}
    try {onHandoff(file,{...result,sharedReference:magneticCorrectionUncertainty(result.rows,shared)});}
    catch(e){setError(e instanceof Error?e.message:String(e));}
  }
  function download(){
    if(!result)return;
    let sharedReference:ReturnType<typeof sharedBaseReference>|null=null;
    try{sharedReference=magneticCorrectionUncertainty(result.rows,shared);}catch(e){setError(e instanceof Error?e.message:String(e));return;}
    const url=URL.createObjectURL(new Blob([JSON.stringify({schema:"magnetic-field-correction-1",...result,sharedReference},null,2)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="magnetic-field-correction.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function invalidate(){setResult(null);setError("");}
  return <section className="project-note"><h2>{t("Magnetic reference-field corrections","Correcciones del campo magnético de referencia")}</h2>
    <p>{t("Calculate diurnal variation from measured base and reference channels, then subtract the main field. Supply aligned main-field values or evaluate IGRF-14 at each observation's geodetic position and decimal year. Field values are in nT.","Calcule la variación diurna con los canales base y de referencia y reste el campo principal. Suministre valores alineados o evalúe IGRF-14 en la posición geodésica y año decimal de cada observación. Los campos están en nT.")}</p>
    <p>{t("Shared base or main-field errors require covariance propagation. The subsequent M03 interpolation does not use these marginal SDs as weights.","Los errores compartidos de base o campo principal requieren propagación de covarianza. La interpolación M03 posterior no usa estas desviaciones marginales como pesos.")}</p>
    <label className="select-control"><span>{t("Input processing state","Estado de procesamiento de entrada")}</span><select className="select" disabled={busy} value={inputState} onChange={e=>{invalidate();setInputState(e.target.value as MagneticInputState);}}>
      <option value="">{t("Select source state","Seleccione el estado de la fuente")}</option>
      <option value="compensated">{t("Compensated total field before reference removal","Campo total compensado antes de retirar las referencias")}</option>
      <option value="diurnal-corrected">{t("Diurnally corrected","Corregido por variación diurna")}</option>
      <option value="anomaly">{t("Main field already removed","Campo principal ya retirado")}</option>
      <option value="levelled">{t("Provider levelled","Nivelado por el proveedor")}</option>
    </select></label>
    <label><input type="checkbox" disabled={busy} checked={aligned} onChange={e=>{invalidate();setAligned(e.target.checked);}}/> {t("Reference channels are aligned to each observation in time and location.","Los canales de referencia están alineados con cada observación en tiempo y ubicación.")}</label>
    {inputState&&inputState!=="compensated"&&<p role="alert">{t("This source has already undergone reference processing. Use its declared channel for QC.","Esta fuente ya tiene procesamiento de referencia. Use su canal declarado para QC.")}</p>}
    <label className="select-control"><span>{t("Main-field source","Fuente del campo principal")}</span><select className="select" disabled={busy} value={mode} onChange={e=>{invalidate();setMode(e.target.value as "supplied"|"igrf");}}>
      <option value="supplied">{t("Supplied channel","Canal suministrado")}</option><option value="igrf">IAGA IGRF-14</option></select></label>
    <pre>{(mode==="igrf"?IGRF14_INPUT_COLUMNS:MAGNETIC_CORRECTION_COLUMNS).join(",")}</pre>
    {mode==="igrf"&&<p>{t("WGS84 latitude and east longitude in degrees, ellipsoidal height in km (−1 to 600), decimal year 1900–2030. Supply main_field_sigma_nt separately; IGRF does not provide this uncertainty here. The model describes the main field and excludes local crustal and external fields.","Latitud y longitud este WGS84 en grados, altura elipsoidal en km (−1 a 600), año decimal 1900–2030. Suministre main_field_sigma_nt por separado. El modelo excluye campos corticales locales y externos.")}</p>}
    <p>ΔB = B<sub>base</sub> − B<sub>base,ref</sub> · B<sub>corr</sub> = B<sub>total</sub> − ΔB · ΔT = B<sub>corr</sub> − B<sub>main</sub></p>
    <label className="select-control"><span>{t("Correction CSV","CSV de corrección")}</span><input className="select" disabled={busy} type="file" accept=".csv,text/csv" onChange={e=>{invalidate();setFile(e.target.files?.[0]??null);setInputState("");setAligned(false);setConfirmed(false);setShared(false);}}/></label>
    <label className="select-control"><span>{t("Base and main-field model references","Referencias de base y campo principal")}</span><input className="select" disabled={busy} value={reference} onChange={e=>{invalidate();setReference(e.target.value);}}/></label>
    <label><input type="checkbox" disabled={busy} checked={confirmed} onChange={e=>{invalidate();setConfirmed(e.target.checked);}}/> {t("Within each row, the supplied channel errors are independent standard deviations.","Dentro de cada fila, los errores de los canales suministrados son desviaciones estándar independientes.")}</label>
    <button className="btn" disabled={!file||!reference.trim()||!confirmed||!aligned||inputState!=="compensated"||busy} onClick={()=>void calculate()}>{t("Calculate magnetic corrections","Calcular correcciones magnéticas")}</button>
    {error&&<p role="alert">{error}</p>}
    {result&&<><p role="status">{result.rows.length} {t("corrected observations","observaciones corregidas")} · ΔT {Math.min(...result.rows.map(r=>r.anomaly_nt)).toFixed(3)}–{Math.max(...result.rows.map(r=>r.anomaly_nt)).toFixed(3)} nT</p>
      <label><input type="checkbox" checked={shared} onChange={e=>setShared(e.target.checked)}/> {t("All rows use the same uncertain base reference.","Todas las filas usan la misma referencia base incierta.")}</label>
      {shared&&<SharedReferenceEvidence rows={result.rows} es={es}/>}
      <label className="select-control"><span>{t("Observation","Observación")}</span><select className="select" value={selected} onChange={e=>setSelected(Number(e.target.value))}>
        {result.rows.map((r,i)=><option key={i} value={i}>{r.line_role} · {r.line_id} · {r.sample_order}</option>)}</select></label>
      <dl>{([[t("Total field","Campo total"),result.rows[selected].total_nt],[t("Base variation","Variación base"),result.rows[selected].diurnal_nt],
        [t("Corrected total","Total corregido"),result.rows[selected].corrected_total_nt],[t("Main field","Campo principal"),result.rows[selected].main_field_nt],
        [t("Total-field anomaly","Anomalía de campo total"),result.rows[selected].anomaly_nt],[t("Conditional SD","Desv. estándar condicional"),result.rows[selected].sigma_nt]] as const).map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value.toLocaleString(es?"es-CL":"en-US",{maximumFractionDigits:4})} nT</dd></div>)}</dl>
      <button className="btn" onClick={download}>{t("Export correction receipt","Exportar recibo de corrección")}</button>
      <button className="btn" onClick={()=>void handoff()}>{t("Use corrected lines for QC","Usar líneas corregidas para QC")}</button></>}
  </section>;
}

function SharedReferenceEvidence({rows,es}:{rows:ReturnType<typeof correctMagneticField>;es:boolean}) {
  try {
    const v=sharedBaseReference(rows);
    return <section><h3>{es?"Incertidumbre de la media":"Mean uncertainty"}</h3>
      <p>ΔT̄ {v.mean_nt.toPrecision(7)} nT · σ {v.shared_mean_sigma_nt.toPrecision(5)} nT</p>
      <p>{es?"Si se ignorara la correlación":"If correlation were ignored"}: {v.incorrectly_independent_mean_sigma_nt.toPrecision(5)} nT</p>
      <p><code>C = D + σ² 11ᵀ</code> · {es?"Los demás errores se suponen independientes.":"Other errors are assumed independent."}</p></section>;
  } catch(e) {return <p role="alert">{e instanceof Error?e.message:String(e)}</p>;}
}
