import { useEffect, useRef, useState } from "react";
import type { MagneticLocalResult } from "../api/magnetic-local";
import { sha256Bytes } from "../api/gravity-source-bridge";
import { color } from "../science";

type Result={compared:number;excluded:number;mean:number;mae:number;rmse:number;differences:(number|null)[][]};
function DifferenceMap({values,es}:{values:(number|null)[][];es:boolean}){
  const ref=useRef<HTMLCanvasElement>(null);
  let limit=0;
  for(const row of values)for(const v of row)if(v!==null)limit=Math.max(limit,Math.abs(v));
  useEffect(()=>{
    const canvas=ref.current,ctx=canvas?.getContext("2d");
    if(!canvas||!ctx||!values.length||!values[0].length)return;
    const ny=values.length,nx=values[0].length;
    canvas.width=nx;canvas.height=ny;
    const image=ctx.createImageData(nx,ny);
    for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
      const v=values[ny-1-j][i],k=4*(j*nx+i);
      const rgb=v===null?[100,105,110]:color(v,[-limit,limit||1],"field").match(/[\d.]+/g)!.map(Number);
      image.data.set([...rgb,255],k);
    }
    ctx.putImageData(image,0,0);
  },[values,limit]);
  return <figure><canvas ref={ref} role="img" aria-label={es?"Diferencia local menos referencia, norte arriba":"Local minus reference difference, north up"} style={{display:"block",width:"100%",maxWidth:820,maxHeight:560,objectFit:"contain",imageRendering:"pixelated"}}/>
    <figcaption>{es?"Diferencia local − referencia":"Local − reference difference"} · −{limit.toPrecision(4)} / 0 / +{limit.toPrecision(4)} nT · {es?"Gris: sin comparación":"Grey: no comparison"}</figcaption></figure>;
}
export function MagneticGridComparison({grid,sourceSha256,crs,heightReference,quantity,es}:{grid:MagneticLocalResult["grid"];sourceSha256:string;crs:string;heightReference:string;quantity:string;es:boolean}){
  const t=(a:string,b:string)=>es?b:a;
  const [file,setFile]=useState<File|null>(null),[confirmed,setConfirmed]=useState(false),[result,setResult]=useState<(Result&{gridSha256:string;crs:string})|null>(null);
  const [error,setError]=useState(""),[busy,setBusy]=useState(false);
  const worker=useRef<Worker|null>(null);
  useEffect(()=>()=>{worker.current?.terminate();},[]);
  function reset(){setResult(null);setError("");}
  async function calculate(){
    if(!file||!confirmed)return;
    reset();setBusy(true);
    try{
      if(!file.size||file.size>32*1048576)throw new Error("Choose an uncompressed GXF up to 32 MiB.");
      const bytes=await file.arrayBuffer(),gridSha256=await sha256Bytes(bytes);
      const w=new Worker(new URL("../workers/magnetic-gxf.worker.ts",import.meta.url),{type:"module"});worker.current=w;
      const value=await new Promise<Result>((resolve,reject)=>{
        w.onmessage=e=>e.data.error?reject(new Error(e.data.error)):resolve(e.data.result as Result);
        w.onerror=()=>reject(new Error("Grid comparison worker failed."));
        w.postMessage({bytes,x:grid.x_easting_m,y:grid.y_northing_m,values:grid.values,mask:grid.support_mask},[bytes]);
      });
      setResult({...value,gridSha256,crs});
    }catch(e){setError(e instanceof Error?e.message:String(e));}
    finally{worker.current?.terminate();worker.current=null;setBusy(false);}
  }
  function download(){
    if(!result)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify({schema:"magnetic-user-grid-comparison-1",sourceCsvSha256:sourceSha256,
      method:"local minus bilinear provider; no datum transformation",heightReference,quantity,...result})],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="magnetic-grid-comparison.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  return <section className="project-note"><h2>{t("Compare a reference grid","Comparar una grilla de referencia")}</h2>
    <p>{t("Load an uncompressed GXF with unrotated bottom-left storage. Reference values must have the same physical quantity, nT units, projected CRS and height reference as the local grid. Bilinear interpolation excludes any cell with missing reference corners.",
      "Cargue un GXF sin comprimir, sin rotación y con origen inferior izquierdo. Los valores deben compartir magnitud física, unidades nT, CRS proyectado y referencia de altura. La interpolación bilineal excluye celdas con esquinas ausentes.")}</p>
    <label className="select-control"><span>GXF</span><input className="select" type="file" accept=".gxf,.txt" disabled={busy} onChange={e=>{reset();setFile(e.target.files?.[0]??null);}}/></label>
    <label><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>{reset();setConfirmed(e.target.checked);}}/> {t("Same quantity, CRS, height reference and nT units confirmed","Confirmo la misma magnitud, CRS, referencia de altura y unidades nT")} · {quantity} · {crs} · {heightReference}</label>
    <button className="btn" disabled={!file||!confirmed||busy} onClick={()=>void calculate()}>{t("Compare grids","Comparar grillas")}</button>
    {error&&<p role="alert">{error}</p>}
    {result&&<><dl><dt>{t("Compared cells","Celdas comparadas")}</dt><dd>{result.compared}</dd><dt>{t("Excluded cells","Celdas excluidas")}</dt><dd>{result.excluded}</dd>
      <dt>{t("Mean difference","Diferencia media")}</dt><dd>{result.mean.toFixed(3)} nT</dd><dt>MAE</dt><dd>{result.mae.toFixed(3)} nT</dd><dt>RMSE</dt><dd>{result.rmse.toFixed(3)} nT</dd></dl>
      <DifferenceMap values={result.differences} es={es}/>
      <button className="btn" onClick={download}>{t("Export comparison","Exportar comparación")}</button></>}
  </section>;
}
