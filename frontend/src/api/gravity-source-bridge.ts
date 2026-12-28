import { csvRecords, PLATE, type GravityOptions, type GravityRow } from "./gravity-local-corrections";
import { validateSourceCovariance, type SourceCovariance } from "./gravity-equivalent-sources";

export type GravitySourceProvenance = {
  schema: "gravity-browser-source-handoff-1";
  correctionSource: {filename:string; sha256:string; citation:string; kind:string; instrument:Record<string,string>; instrumentCitation:string; options:GravityOptions};
  geometrySource: {filename:string; sha256:string; metricCrs:string; mappingCitation:string};
  correctedCsvSha256: string;
  covariance?: { model:"common_plate_density"; citation:string; sha256:string };
};

/** First-order common density error plus independent remaining primitive errors.
 * Geoid and terrain correlations cannot be inferred from marginal uncertainties.
 */
export function commonDensityCovariance(rows:GravityRow[], options:GravityOptions, citation:string):SourceCovariance {
  if(options.uncertainty!=="independent" || options.target!=="bouguer_disturbance" ||
    !Number.isFinite(options.densitySigma) || options.densitySigma<=0 || !citation.trim() ||
    rows.length<20 || rows.length>160 || rows.some(r=>(r.geoidSigma??0)!==0 || r.components.geoid!==0 || r.components.terrain!==0))
    throw new Error("Common density propagation requires 20–160 Bouguer stations, independent primitive errors, zero geoid uncertainty and a density reference.");
  const sensitivity=rows.map(r=>-PLATE*(r.surface+(options.heightDatum==="orthometric"?r.geoid!:0))*options.densitySigma);
  const independent=rows.map(r=>Object.entries(r.components).filter(([k])=>k!=="density").reduce((s,[,v])=>s+v*v,0));
  const matrix=rows.map((_,i)=>rows.map((__,j)=>sensitivity[i]*sensitivity[j]+(i===j?independent[i]:0)));
  if(matrix.some((r,i)=>!Number.isFinite(rows[i].sigma)||rows[i].sigma<=0||r.some(v=>!Number.isFinite(v))))
    throw new Error("Invalid propagated covariance or station uncertainty.");
  return {stationIds:rows.map(r=>r.id),matrix,citation:citation.trim()};
}

export async function sha256Bytes(bytes:ArrayBuffer):Promise<string> {
  return [...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(v=>v.toString(16).padStart(2,"0")).join("");
}

/** Join corrected observations to explicitly partitioned metric geometry by station ID. */
export function prepareBrowserSources(rows:GravityRow[], options:GravityOptions, geometry:string, covariance?:SourceCovariance):string {
  if(covariance)validateSourceCovariance(rows.map(r=>({id:r.id,x:0,y:0,z:0,value:r.value,sigma:r.sigma,partition:"train"})),covariance);
  if(options.uncertainty!=="independent" || options.target==="terrain_adjusted_disturbance" ||
     (covariance && (options.target!=="bouguer_disturbance" || options.densitySigma<=0)) ||
     rows.some(r=>(!covariance && r.components.density!==0) || (r.geoidSigma??0)!==0 || r.components.geoid!==0))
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
