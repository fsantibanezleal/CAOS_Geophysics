import { useState } from "react";
import { levelMagneticTies, leveledMagneticCsv, type MagneticCrossing } from "../api/magnetic-tie-leveling";
import type { MagneticLocalResult } from "../api/magnetic-local";
import type { MagneticCorrectionHandoff } from "./MagneticFieldCorrection";

export type MagneticLevelingReceipt={sourceCsvSha256:string;leveledCsvSha256:string;fit:ReturnType<typeof levelMagneticTies>;correction?:MagneticCorrectionHandoff;previousLeveling?:MagneticLevelingReceipt};
export function MagneticTieLeveling({crossings,samples,sourceSha256,es,onHandoff}:{crossings:MagneticCrossing[];samples:MagneticLocalResult["survey_samples"];sourceSha256:string;es:boolean;onHandoff:(file:File,receipt:MagneticLevelingReceipt)=>void}) {
  const t=(a:string,b:string)=>es?b:a;
  const ties=[...new Set(crossings.map(c=>c.role_a==="tie"?c.line_a:c.line_b))].sort();
  const flights=[...new Set(samples.filter(s=>s.role==="flight").map(s=>s.line_id))];
  const [held,setHeld]=useState<string[]>([]), [height,setHeight]=useState("0"), [fit,setFit]=useState<ReturnType<typeof levelMagneticTies>|null>(null), [error,setError]=useState("");
  const invalidate=()=>{setFit(null);setError("");};
  function calculate(){
    try{if(!height.trim())throw new Error("Enter a height tolerance.");setFit(levelMagneticTies(crossings,flights,held,Number(height)));setError("");}
    catch(e){setError(e instanceof Error?e.message:String(e));setFit(null);}
  }
  function download(kind:"receipt"|"csv"){
    if(!fit)return;
    try{
      const body=kind==="csv"?leveledMagneticCsv(samples,fit):JSON.stringify({sourceCsvSha256:sourceSha256,...fit},null,2);
      const url=URL.createObjectURL(new Blob([body],{type:kind==="csv"?"text/csv":"application/json"}));
      const a=document.createElement("a");a.href=url;a.download=kind==="csv"?"leveled-magnetic-lines.csv":"magnetic-tie-leveling.json";a.click();
      setTimeout(()=>URL.revokeObjectURL(url),30000);setError("");
    }catch(e){setError(e instanceof Error?e.message:String(e));}
  }
  async function handoff(){
    if(!fit)return;
    try{
      const file=new File([leveledMagneticCsv(samples,fit)],"leveled-magnetic-lines.csv",{type:"text/csv"});
      const hash=await crypto.subtle.digest("SHA-256",await file.arrayBuffer());
      const leveledCsvSha256=[...new Uint8Array(hash)].map(v=>v.toString(16).padStart(2,"0")).join("");
      onHandoff(file,{sourceCsvSha256:sourceSha256,leveledCsvSha256,fit});
    }catch(e){setError(e instanceof Error?e.message:String(e));}
  }
  return <section className="project-note"><h2>{t("Tie-line leveling","Nivelación con líneas de amarre")}</h2>
    <p>{t("Estimate one constant offset per flight line from training ties, keeping ties fixed. Select complete ties for independent evaluation. Height-incompatible crossings are excluded. This does not correct drift or establish a common elevation.","Estime un desplazamiento constante por línea de vuelo usando amarres de ajuste. Seleccione amarres completos para evaluación. Se excluyen cruces con alturas incompatibles. No corrige deriva ni establece una elevación común.")}</p>
    <label className="select-control"><span>{t("Maximum crossing height difference [m]","Diferencia máxima de altura en cruces [m]")}</span><input className="select" type="number" min="0" value={height} onChange={e=>{invalidate();setHeight(e.target.value);}}/></label>
    <fieldset><legend>{t("Hold out complete tie lines","Reservar líneas de amarre completas")}</legend>
      {ties.map(id=><label key={id}><input type="checkbox" checked={held.includes(id)} onChange={e=>{invalidate();setHeld(old=>e.target.checked?[...old,id]:old.filter(v=>v!==id));}}/> {id} </label>)}</fieldset>
    <button className="btn" disabled={!held.length||held.length>=ties.length} onClick={calculate}>{t("Fit flight offsets","Ajustar desplazamientos")}</button>
    {error&&<p role="alert">{error}</p>}
    {fit&&<><p role="status">{t("Held-out supported crossings","Cruces reservados soportados")} {fit.validation.supported}/{fit.validation.total} · RMSE {fit.validation.beforeRmse?.toPrecision(5)??"N/A"} → {fit.validation.afterRmse?.toPrecision(5)??"N/A"}</p>
      <div className="processing-summary">{fit.offsets.map(o=><span key={o.flight}><strong>{o.flight}</strong> · {o.offset?.toPrecision(5)??"N/A"} · n={o.trainingCount}</span>)}</div>
      <button className="btn" onClick={()=>download("receipt")}>{t("Export leveling evidence","Exportar evidencia de nivelación")}</button>
      <button className="btn" onClick={()=>download("csv")}>{t("Export leveled lines","Exportar líneas niveladas")}</button>
      <button className="btn" onClick={()=>void handoff()}>{t("Use leveled lines for QC","Usar líneas niveladas para QC")}</button></>}
  </section>;
}
