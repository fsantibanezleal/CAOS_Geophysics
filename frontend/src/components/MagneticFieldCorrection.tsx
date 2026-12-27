import { useState } from "react";
import { correctMagneticField, magneticCorrectionHandoff, MAGNETIC_CORRECTION_COLUMNS } from "../api/magnetic-field-correction";
import { sha256Bytes } from "../api/gravity-source-bridge";

export type MagneticCorrectionHandoff={originalFilename:string; originalSha256:string; reference:string; independent:true; correctedCsvSha256:string; rows:ReturnType<typeof correctMagneticField>};

export function MagneticFieldCorrection({es,onHandoff}:{es:boolean;onHandoff:(file:File,receipt:MagneticCorrectionHandoff)=>void}) {
  const t=(en:string,sp:string)=>es?sp:en;
  const [file,setFile]=useState<File|null>(null), [reference,setReference]=useState(""), [confirmed,setConfirmed]=useState(false);
  const [error,setError]=useState(""), [result,setResult]=useState<MagneticCorrectionHandoff|null>(null), [busy,setBusy]=useState(false);
  async function calculate(){
    setError("");setResult(null);
    if(!file||!confirmed||!reference.trim())return;
    setBusy(true);
    try {
      if(!file.size||file.size>16*1024*1024)throw new Error(t("Choose a CSV up to 16 MiB.","Seleccione un CSV de hasta 16 MiB."));
      const bytes=await file.arrayBuffer(), rows=correctMagneticField(new TextDecoder("utf-8",{fatal:true}).decode(bytes),true);
      const corrected=new File([magneticCorrectionHandoff(rows)],"corrected-magnetic-lines.csv",{type:"text/csv"});
      setResult({originalFilename:file.name,originalSha256:await sha256Bytes(bytes),reference:reference.trim(),independent:true,
        correctedCsvSha256:await sha256Bytes(await corrected.arrayBuffer()),rows});
    }catch(e){setError(e instanceof Error?e.message:String(e));}finally{setBusy(false);}
  }
  async function handoff(){
    if(!result)return;
    const file=new File([magneticCorrectionHandoff(result.rows)],"corrected-magnetic-lines.csv",{type:"text/csv"});
    if(await sha256Bytes(await file.arrayBuffer())!==result.correctedCsvSha256){setError("Corrected CSV identity mismatch.");return;}
    onHandoff(file,result);
  }
  function download(){
    if(!result)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify({schema:"magnetic-field-correction-1",...result},null,2)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="magnetic-field-correction.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function invalidate(){setResult(null);setError("");}
  return <section className="project-note"><h2>{t("Magnetic reference-field corrections","Correcciones del campo magnético de referencia")}</h2>
    <p>{t("Calculate diurnal variation from measured base and reference channels, subtract it from total field, then subtract the supplied main field. All fields are in nT. Reference values must already be aligned to each observation.","Calcule la variación diurna con los canales base y de referencia, réstela del campo total y reste el campo principal suministrado. Todos los campos están en nT. Las referencias deben estar alineadas con cada observación.")}</p>
    <p>{t("Shared base or main-field errors require covariance propagation. The subsequent M03 interpolation does not use these marginal SDs as weights.","Los errores compartidos de base o campo principal requieren propagación de covarianza. La interpolación M03 posterior no usa estas desviaciones marginales como pesos.")}</p>
    <pre>{MAGNETIC_CORRECTION_COLUMNS.join(",")}</pre>
    <p>ΔB = B<sub>base</sub> − B<sub>base,ref</sub> · B<sub>corr</sub> = B<sub>total</sub> − ΔB · ΔT = B<sub>corr</sub> − B<sub>main</sub></p>
    <label className="select-control"><span>{t("Correction CSV","CSV de corrección")}</span><input className="select" type="file" accept=".csv,text/csv" onChange={e=>{invalidate();setFile(e.target.files?.[0]??null);}}/></label>
    <label className="select-control"><span>{t("Base and main-field model references","Referencias de base y campo principal")}</span><input className="select" value={reference} onChange={e=>{invalidate();setReference(e.target.value);}}/></label>
    <label><input type="checkbox" checked={confirmed} onChange={e=>{invalidate();setConfirmed(e.target.checked);}}/> {t("The supplied channel errors are independent standard deviations.","Los errores de los canales suministrados son desviaciones estándar independientes.")}</label>
    <button className="btn" disabled={!file||!reference.trim()||!confirmed||busy} onClick={()=>void calculate()}>{t("Calculate magnetic corrections","Calcular correcciones magnéticas")}</button>
    {error&&<p role="alert">{error}</p>}
    {result&&<><p role="status">{result.rows.length} {t("corrected observations","observaciones corregidas")} · ΔT {Math.min(...result.rows.map(r=>r.anomaly_nt)).toFixed(3)}–{Math.max(...result.rows.map(r=>r.anomaly_nt)).toFixed(3)} nT</p>
      <button className="btn" onClick={download}>{t("Export correction receipt","Exportar recibo de corrección")}</button>
      <button className="btn" onClick={()=>void handoff()}>{t("Use corrected lines for QC","Usar líneas corregidas para QC")}</button></>}
  </section>;
}
