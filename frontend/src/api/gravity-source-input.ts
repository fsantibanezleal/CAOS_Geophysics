import { csvRecords } from "./gravity-local-corrections";
import type { SourceStation } from "./gravity-equivalent-sources";

export function parseSourceStations(text:string):SourceStation[] {
  const rows=csvRecords(text.replace(/^\uFEFF/,"")), header=rows.shift()?.map(x=>x.trim())??[];
  const keys=["station_id","easting_m","northing_m","upward_m","disturbance_mgal","sigma_mgal","partition","mask_reason"];
  if(header.length!==keys.length||new Set(header).size!==keys.length||keys.some(k=>!header.includes(k))) throw new Error("CSV requires "+keys.join(",")+".");
  if(rows.length<20||rows.length>160) throw new Error("Browser calculation requires 20–160 stations.");
  return rows.map((row,i)=>{
    if(row.length!==keys.length)throw new Error(`Row ${i+2}: invalid column count.`);
    const get=(k:string)=>row[header.indexOf(k)].trim();
    const num=(k:string)=>{const raw=get(k);if(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)||!Number.isFinite(Number(raw)))throw new Error(`Row ${i+2}: invalid ${k}.`);return Number(raw);};
    const partition=get("partition");
    if(partition!=="train"&&partition!=="holdout"&&partition!=="masked")throw new Error(`Row ${i+2}: invalid partition.`);
    const reason=get("mask_reason");
    if((partition==="masked")!==Boolean(reason))throw new Error(`Row ${i+2}: only masked stations require a reason.`);
    return {id:get("station_id"),x:num("easting_m"),y:num("northing_m"),z:num("upward_m"),value:num("disturbance_mgal"),sigma:num("sigma_mgal"),partition,...(reason?{reason}:{})};
  });
}
