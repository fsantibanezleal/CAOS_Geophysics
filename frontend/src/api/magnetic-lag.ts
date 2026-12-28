import { csvRecords } from "./gravity-local-corrections";

export const LAG_COLUMNS = ["line_id", "line_role", "sample_order", "time_s", "easting_m", "northing_m", "sensor_height_m", "value_nt"] as const;
export function alignMagneticLag(csv: string, lag: number, maxGap: number) {
  if (!Number.isFinite(lag) || lag < 0 || !Number.isFinite(maxGap) || maxGap <= 0) throw new Error("Invalid lag or navigation gap.");
  const records = csvRecords(csv.replace(/^\uFEFF/, ""), 25000), header = records.shift()?.map(x => x.trim()) ?? [];
  if (header.length !== LAG_COLUMNS.length || new Set(header).size !== header.length || LAG_COLUMNS.some(k => !header.includes(k))) throw new Error("Invalid lag CSV columns.");
  if (!records.length || records.length > 25000) throw new Error("Provide 1–25,000 observations.");
  type Nav = { order:number; time:number; x:number; y:number; z:number };
  const lines = new Map<string, Nav[]>();
  const rows = records.map((row, index) => {
    if (row.length !== header.length) throw new Error(`Row ${index}: column count.`);
    const get = (k:typeof LAG_COLUMNS[number]) => row[header.indexOf(k)].trim();
    const num = (k:typeof LAG_COLUMNS[number]) => { const s=get(k); if(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(s)||!Number.isFinite(Number(s))) throw new Error(`Row ${index}: invalid ${k}.`); return Number(s); };
    const line=get("line_id"), role=get("line_role");
    if (!line || !["flight","tie"].includes(role)) throw new Error(`Row ${index}: invalid line.`);
    const key=JSON.stringify([role,line]), list=lines.get(key)??[];
    const nav={order:num("sample_order"),time:num("time_s"),x:num("easting_m"),y:num("northing_m"),z:num("sensor_height_m")};
    const prev=list.at(-1); if(prev&&(nav.order<=prev.order||nav.time<=prev.time)) throw new Error("Order and time must increase within each line.");
    list.push(nav); lines.set(key,list);
    return {key,line,role,index,nav,field:num("value_nt")};
  });
  const aligned: Array<{source_row:number;line_id:string;line_role:string;sample_order:number;field_time_s:number;navigation_time_s:number;easting_m:number;northing_m:number;sensor_height_m:number;value_nt:number}> = [];
  const excluded: Array<{row:number;reason:string}> = [];
  for (const r of rows) {
    const line=lines.get(r.key)!, target=r.nav.time-lag;
    if(!Number.isFinite(target)) throw new Error("Nonfinite navigation time.");
    let lo=0,hi=line.length;
    while(lo<hi){const mid=(lo+hi)>>>1;if(line[mid].time<target)lo=mid+1;else hi=mid;}
    let xyz:Pick<Nav,"x"|"y"|"z">;
    if(lo<line.length&&line[lo].time===target) xyz=line[lo];
    else if(lo===0||lo===line.length){excluded.push({row:r.index,reason:"outside_navigation"});continue;}
    else {
      const a=line[lo-1],b=line[lo];
      if(b.time-a.time>maxGap){excluded.push({row:r.index,reason:"navigation_gap"});continue;}
      const f=(target-a.time)/(b.time-a.time);
      xyz={x:a.x+f*(b.x-a.x),y:a.y+f*(b.y-a.y),z:a.z+f*(b.z-a.z)};
      if(![f,xyz.x,xyz.y,xyz.z].every(Number.isFinite)) throw new Error("Nonfinite interpolated navigation.");
    }
    aligned.push({source_row:r.index,line_id:r.line,line_role:r.role,sample_order:r.nav.order,field_time_s:r.nav.time,navigation_time_s:target,easting_m:xyz.x,northing_m:xyz.y,sensor_height_m:xyz.z,value_nt:r.field});
  }
  return {schema:"magnetic-lag-alignment-1" as const,lag_s:lag,max_gap_s:maxGap,rows:aligned,excluded,convention:"field(t) assigned to navigation(t-lag); linear interpolation within each line only"};
}
export function lagHandoff(rows:ReturnType<typeof alignMagneticLag>["rows"]):string {
  const q=(v:string|number)=>`"${String(v).replace(/"/g,'""')}"`;
  return ["easting,northing,line_id,line_role,sensor_height_m,sample_order,value",...rows.map(r=>[r.easting_m,r.northing_m,r.line_id,r.line_role,r.sensor_height_m,r.sample_order,r.value_nt].map(q).join(","))].join("\n");
}
