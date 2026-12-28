import { csvRecords } from "./gravity-local-corrections";

/** Corrections use supplied reference channels. No IGRF coefficients or temporal interpolation are inferred. */
export const MAGNETIC_CORRECTION_COLUMNS = ["easting","northing","line_id","line_role","sensor_height_m","sample_order","total_nt","base_nt","base_reference_nt","main_field_nt","total_sigma_nt","base_sigma_nt","base_reference_sigma_nt","main_field_sigma_nt"] as const;

export function correctMagneticField(csv:string, independent:boolean) {
  if(!independent) throw new Error("Confirm independent channel errors before propagating uncertainty.");
  const rows=csvRecords(csv.replace(/^\uFEFF/,""),25000), header=rows.shift()?.map(v=>v.trim())??[];
  if(header.length!==MAGNETIC_CORRECTION_COLUMNS.length || new Set(header).size!==header.length || MAGNETIC_CORRECTION_COLUMNS.some(k=>!header.includes(k))) throw new Error("CSV must contain exactly the declared correction columns.");
  if(rows.length<1||rows.length>25000)throw new Error("Provide 1–25,000 observations.");
  const seen=new Set<string>();
  return rows.map((row,i)=>{
    if(row.length!==header.length)throw new Error(`Row ${i+2}: column count.`);
    const get=(k:typeof MAGNETIC_CORRECTION_COLUMNS[number])=>row[header.indexOf(k)].trim();
    const num=(k:typeof MAGNETIC_CORRECTION_COLUMNS[number])=>{const s=get(k);if(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(s)||!Number.isFinite(Number(s)))throw new Error(`Row ${i+2}: invalid ${k}.`);return Number(s);};
    const line=get("line_id"), role=get("line_role"), order=num("sample_order"), key=JSON.stringify([role,line,order]);
    if(!line||!['flight','tie'].includes(role)||seen.has(key))throw new Error(`Row ${i+2}: invalid or duplicate line identity/order.`);
    seen.add(key);
    const total=num("total_nt"), base=num("base_nt"), reference=num("base_reference_nt"), main=num("main_field_nt");
    const sigmas=[num("total_sigma_nt"),num("base_sigma_nt"),num("base_reference_sigma_nt"),num("main_field_sigma_nt")];
    if(sigmas.some(v=>v<0))throw new Error(`Row ${i+2}: negative uncertainty.`);
    const diurnal=base-reference, corrected=total-diurnal, anomaly=corrected-main, sigma=Math.hypot(...sigmas);
    if(![diurnal,corrected,anomaly,sigma].every(Number.isFinite))throw new Error(`Row ${i+2}: nonfinite result.`);
    return {line_id:line,line_role:role,easting:num("easting"),northing:num("northing"),sensor_height_m:num("sensor_height_m"),sample_order:order,total_nt:total,base_nt:base,base_reference_nt:reference,main_field_nt:main,
      total_sigma_nt:sigmas[0],base_sigma_nt:sigmas[1],base_reference_sigma_nt:sigmas[2],main_field_sigma_nt:sigmas[3],diurnal_nt:diurnal,corrected_total_nt:corrected,anomaly_nt:anomaly,sigma_nt:sigma};
  });
}

export function magneticCorrectionHandoff(rows:ReturnType<typeof correctMagneticField>):string {
  const quote=(v:string|number)=>`"${String(v).replace(/"/g,'""')}"`;
  return ["easting,northing,line_id,line_role,sensor_height_m,sample_order,value",...rows.map(r=>
    [r.easting,r.northing,r.line_id,r.line_role,r.sensor_height_m,r.sample_order,r.anomaly_nt].map(quote).join(","))].join("\n");
}
