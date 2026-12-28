import { useState } from "react";
import { alignMagneticLag, lagHandoff, LAG_COLUMNS } from "../api/magnetic-lag";
import { sha256Bytes } from "../api/gravity-source-bridge";

export type MagneticLagReceipt = { originalFilename:string; originalSha256:string; alignedCsvSha256:string; reference:string; alignment:ReturnType<typeof alignMagneticLag> };
export function MagneticLagAlignment({es,onHandoff}:{es:boolean;onHandoff:(file:File,receipt:MagneticLagReceipt)=>void}) {
  const t=(a:string,b:string)=>es?b:a;
  const [file,setFile]=useState<File|null>(null),[lag,setLag]=useState(""),[gap,setGap]=useState(""),[reference,setReference]=useState("");
  const [confirmed,setConfirmed]=useState(false),[receipt,setReceipt]=useState<MagneticLagReceipt|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const reset=()=>{setReceipt(null);setError("");};
  async function calculate(){
    reset();if(!file||!lag.trim()||!gap.trim()||!reference.trim()||!confirmed)return;
    setBusy(true);
    try{
      if(!file.size||file.size>16*1024*1024)throw new Error(t("Select a CSV up to 16 MiB.","Seleccione un CSV de hasta 16 MiB."));
      const bytes=await file.arrayBuffer(), alignment=alignMagneticLag(new TextDecoder("utf-8",{fatal:true}).decode(bytes),Number(lag),Number(gap));
      const out=new File([lagHandoff(alignment.rows)],"lag-aligned-magnetic-lines.csv",{type:"text/csv"});
      setReceipt({originalFilename:file.name,originalSha256:await sha256Bytes(bytes),alignedCsvSha256:await sha256Bytes(await out.arrayBuffer()),reference:reference.trim(),alignment});
    }catch(e){setError(e instanceof Error?e.message:String(e));}finally{setBusy(false);}
  }
  async function handoff(){
    if(!receipt)return;
    const out=new File([lagHandoff(receipt.alignment.rows)],"lag-aligned-magnetic-lines.csv",{type:"text/csv"});
    if(await sha256Bytes(await out.arrayBuffer())!==receipt.alignedCsvSha256){setError("Aligned CSV identity mismatch.");return;}
    onHandoff(out,receipt);
  }
  return <section className="project-note"><h2>{t("Navigation lag alignment","Alineación del retardo de navegación")}</h2>
    <p>{t("For a documented positive delay, the field recorded at time t is assigned to navigation at t − lag. Interpolation stays within each line. Out-of-range samples and navigation gaps are excluded.","Para un retardo positivo documentado, el campo registrado en t se asigna a navegación en t − retardo. La interpolación permanece dentro de cada línea. Se excluyen muestras fuera de rango y brechas de navegación.")}</p>
    <pre>{LAG_COLUMNS.join(",")}</pre>
    <label className="select-control"><span>{t("Timed field and navigation CSV","CSV de campo y navegación con tiempo")}</span><input className="select" type="file" accept=".csv,text/csv" disabled={busy} onChange={e=>{reset();setFile(e.target.files?.[0]??null);}}/></label>
    {([[lag,setLag,t("Measured lag [s]","Retardo medido [s]")],[gap,setGap,t("Maximum navigation gap [s]","Brecha máxima de navegación [s]")]] as const).map(([value,set,label])=><label key={label} className="select-control"><span>{label}</span><input className="select" type="number" min="0" step="any" disabled={busy} value={value} onChange={e=>{reset();set(e.target.value);}}/></label>)}
    <label className="select-control"><span>{t("Lag calibration and navigation reference","Referencia de calibración y navegación")}</span><input className="select" disabled={busy} value={reference} onChange={e=>{reset();setReference(e.target.value);}}/></label>
    <label><input type="checkbox" disabled={busy} checked={confirmed} onChange={e=>{reset();setConfirmed(e.target.checked);}}/> {t("The timestamps share a time base, the lag convention is verified, and values are total-field anomalies in nT.","Las marcas temporales comparten una base de tiempo, la convención está verificada y los valores son anomalías de campo total en nT.")}</label>
    <button className="btn" disabled={busy||!file||!lag.trim()||!gap.trim()||!reference.trim()||!confirmed} onClick={()=>void calculate()}>{t("Align navigation","Alinear navegación")}</button>
    {error&&<p role="alert">{error}</p>}
    {receipt&&<><p role="status">{receipt.alignment.rows.length} {t("aligned","alineadas")} · {receipt.alignment.excluded.length} {t("excluded","excluidas")}</p>
      <details><summary>{t("Excluded source rows","Filas originales excluidas")}</summary><ul>{receipt.alignment.excluded.map(r=><li key={r.row}>{r.row}: {r.reason}</li>)}</ul></details>
      <button className="btn" disabled={!receipt.alignment.rows.length} onClick={()=>void handoff()}>{t("Use aligned lines for QC","Usar líneas alineadas para QC")}</button></>}
  </section>;
}
