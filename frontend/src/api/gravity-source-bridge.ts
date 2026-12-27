import { csvRecords, type GravityOptions, type GravityRow } from "./gravity-local-corrections";

export type GravitySourceProvenance = {
  schema: "gravity-browser-source-handoff-1";
  correctionSource: {filename:string; sha256:string; citation:string; kind:string; instrument:Record<string,string>; instrumentCitation:string; options:GravityOptions};
  geometrySource: {filename:string; sha256:string; metricCrs:string; mappingCitation:string};
  correctedCsvSha256: string;
};

export async function sha256Bytes(bytes:ArrayBuffer):Promise<string> {
  return [...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(v=>v.toString(16).padStart(2,"0")).join("");
}

/** Join corrected observations to explicitly partitioned metric geometry by station ID. */
export function prepareBrowserSources(rows:GravityRow[], options:GravityOptions, geometry:string):string {
  if(options.uncertainty!=="independent" || options.target==="terrain_adjusted_disturbance" ||
     rows.some(r=>r.components.density!==0 || r.components.geoid!==0))
    throw new Error("Browser fit requires independent station errors without shared density, geoid or terrain terms. Use the native covariance workflow.");
  const records=csvRecords(geometry.replace(/^\uFEFF/,"")), header=records.shift()?.map(s=>s.trim())??[];
  const keys=["station_id","easting_m","northing_m","partition","mask_reason"];
  if(header.length!==keys.length||new Set(header).size!==keys.length||keys.some(k=>!header.includes(k)))throw new Error("Invalid geometry columns.");
  const positions=new Map<string,string[]>();
  for(const record of records){
    if(record.length!==keys.length)throw new Error("Invalid geometry row shape.");
    const values=keys.map(k=>record[header.indexOf(k)].trim());
    if(!values[0]||positions.has(values[0]))throw new Error("Duplicate or missing geometry station ID.");
    positions.set(values[0],values);
  }
  if(positions.size!==rows.length||rows.some(r=>!positions.has(r.id)))throw new Error("Geometry must match every corrected station exactly.");
  const quote=(s:string)=>'"'+s.replace(/"/g,'""')+'"';
  const output=["station_id,easting_m,northing_m,upward_m,disturbance_mgal,sigma_mgal,partition,mask_reason"];
  for(const r of rows){
    const [,x,y,partition,reason]=positions.get(r.id)!;
    const z=r.receiver+(options.heightDatum==="orthometric"?r.geoid!:0);
    if(![x,y].every(v=>/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(v)&&Number.isFinite(Number(v))))throw new Error("Invalid metric geometry.");
    output.push([r.id,x,y,String(z),String(r.value),String(r.sigma),partition,reason].map(quote).join(","));
  }
  return output.join("\n");
}
