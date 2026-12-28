import { useEffect, useState } from "react";
import { PlotCard } from "@fasl-work/caos-app-shell";
import { appBase, color, format } from "../science";
import { Legend } from "./ScientificPlots";

type Comparison={schema:string;parentResultSha256:string;providerSha256:string;datumGridSha256:string;
  compared:number;excluded:number;mean_nt:number;mae_nt:number;rmse_nt:number;
  samples:{x_easting_m:number[];y_northing_m:number[];provider_nt:(number|null)[][];difference_nt:(number|null)[][]}};
const path="data/field/amargosa/provider-grid-comparison-v1.json";
const pin="96f993a9cf98c0d4a2eec4f5dab2c7a8eb167830b21d03d5dd5be93c73ebfc09";
export function AmargosaProviderComparison({es,parentSha256}:{es:boolean;parentSha256:string}) {
  const t=(a:string,b:string)=>es?b:a;
  const [data,setData]=useState<Comparison|null>(null),[error,setError]=useState(""),[layer,setLayer]=useState<"provider"|"difference">("difference");
  useEffect(()=>{
    const controller=new AbortController();
    (async()=>{
      const response=await fetch(appBase+path,{signal:controller.signal});
      if(!response.ok)throw new Error(`HTTP ${response.status}`);
      const bytes=await response.arrayBuffer(), hash=await crypto.subtle.digest("SHA-256",bytes);
      if([...new Uint8Array(hash)].map(v=>v.toString(16).padStart(2,"0")).join("")!==pin)throw new Error("Provider comparison digest mismatch.");
      const value=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes)) as Comparison;
      const s=value.samples;
      if(value.schema!=="amargosa-provider-grid-comparison-1"||value.parentResultSha256!==parentSha256||
        !s||s.x_easting_m.length<2||s.y_northing_m.length<2||
        [s.provider_nt,s.difference_nt].some(grid=>grid.length!==s.y_northing_m.length||
          grid.some(row=>row.length!==s.x_easting_m.length||row.some(v=>v!==null&&!Number.isFinite(v)))))
        throw new Error("Provider comparison contract mismatch.");
      setData(value);
    })().catch(e=>{if(!controller.signal.aborted)setError(String(e));});
    return ()=>controller.abort();
  },[parentSha256]);
  if(error)return <p role="alert">{error}</p>;
  if(!data)return null;
  const s=data.samples, grid=layer==="provider"?s.provider_nt:s.difference_nt;
  const values=grid.flat().filter((v):v is number=>v!==null);
  const lo=Math.min(...values),hi=Math.max(...values),range:[number,number]=lo===hi?[lo-.5,hi+.5]:[lo,hi];
  const nx=s.x_easting_m.length,ny=s.y_northing_m.length;
  return <section><h3>{t("USGS grid comparison","Comparación con grilla USGS")}</h3>
    <div className="amargosa-controls"><button className="btn" aria-pressed={layer==="provider"} onClick={()=>setLayer("provider")}>{t("Provider field","Campo del proveedor")}</button>
      <button className="btn" aria-pressed={layer==="difference"} onClick={()=>setLayer("difference")}>{t("Local minus provider","Local menos proveedor")}</button></div>
    <PlotCard title={layer==="provider"?t("USGS grid at local cells","Grilla USGS en celdas locales"):t("Difference at supported cells","Diferencia en celdas soportadas")} lane="replay" provenance="real" note={t("NADCON5 transformation to NAD83 / UTM 11N","Transformación NADCON5 a NAD83 / UTM 11N")}>
      <svg viewBox={`0 0 ${nx} ${ny}`} role="img" aria-label={t("Provider grid comparison map","Mapa de comparación con proveedor")} style={{width:"100%",maxWidth:720,display:"block"}}>
        {grid.flatMap((row,y)=>row.map((v,x)=>v===null?null:<rect key={`${x}-${y}`} x={x} y={ny-1-y} width={1} height={1} fill={color(v,range,"field")}>
          <title>{s.x_easting_m[x]} E · {s.y_northing_m[y]} N · {v.toFixed(3)} nT</title></rect>))}
      </svg><Legend range={range} unit="nT" palette="field"/>
    </PlotCard>
    <dl className="amargosa-score"><dt>{t("Compared cells","Celdas comparadas")}</dt><dd>{data.compared}</dd>
      <dt>{t("Excluded cells","Celdas excluidas")}</dt><dd>{data.excluded}</dd>
      <dt>{t("Mean difference","Diferencia media")}</dt><dd>{format(data.mean_nt)} nT</dd><dt>MAE</dt><dd>{format(data.mae_nt)} nT</dd><dt>RMSE</dt><dd>{format(data.rmse_nt)} nT</dd></dl>
    <p>{t("The USGS minimum-curvature grid is sampled bilinearly in its native NAD83 frame. Differences include different interpolation, support and source selection. They are not geological errors.","La grilla USGS de curvatura mínima se muestrea bilinealmente en NAD83. Las diferencias incluyen cambios de interpolación, soporte y selección de datos. No son errores geológicos.")}</p>
    <a href={appBase+path} download>{t("Download comparison and provenance","Descargar comparación y procedencia")}</a>
  </section>;
}
