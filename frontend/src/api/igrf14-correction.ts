import { csvRecords } from "./gravity-local-corrections";
import { correctMagneticField, MAGNETIC_CORRECTION_COLUMNS } from "./magnetic-field-correction";
import { igrf14 } from "./igrf14";

export const IGRF14_SHA256="8f8d88403028fc4ee92c4f38d97b46e0a87e2cfc496045b43c9e26c1d6b0903c";
export const IGRF14_INPUT_COLUMNS=[...MAGNETIC_CORRECTION_COLUMNS.filter(c=>c!=="main_field_nt"),
  "latitude_deg","longitude_deg","ellipsoidal_height_km","decimal_year"];

/** Replace only the main-field channel. Coordinates must be explicitly geodetic. */
export function correctWithIgrf14(csv:string,independent:boolean) {
  const records=csvRecords(csv.replace(/^\uFEFF/,""),25000), header=records.shift()?.map(v=>v.trim())??[];
  if(header.length!==IGRF14_INPUT_COLUMNS.length || new Set(header).size!==header.length ||
    IGRF14_INPUT_COLUMNS.some(c=>!header.includes(c))) throw new Error("CSV must contain exactly the IGRF correction columns.");
  if(records.length<1||records.length>25000)throw new Error("Provide 1–25,000 observations.");
  const evaluations: {latitude:number;longitude:number;heightKm:number;year:number;field:ReturnType<typeof igrf14>}[]=[];
  const quote=(v:string)=>`"${v.replace(/"/g,'""')}"`;
  const converted=records.map((row,i)=>{
    if(row.length!==header.length)throw new Error(`Row ${i+2}: column count.`);
    const get=(k:string)=>row[header.indexOf(k)].trim();
    const num=(k:string)=>{const v=get(k);if(!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(v)||!Number.isFinite(Number(v)))throw new Error(`Row ${i+2}: invalid ${k}.`);return Number(v);};
    const latitude=num("latitude_deg"),longitude=num("longitude_deg"),heightKm=num("ellipsoidal_height_km"),year=num("decimal_year");
    const field=igrf14(latitude,longitude,heightKm,year);
    evaluations.push({latitude,longitude,heightKm,year,field});
    return MAGNETIC_CORRECTION_COLUMNS.map(c=>quote(c==="main_field_nt"?String(field.total_nt):get(c))).join(",");
  });
  return {rows:correctMagneticField(MAGNETIC_CORRECTION_COLUMNS.join(",")+"\n"+converted.join("\n"),independent),
    model:{name:"IGRF-14" as const,coefficientSha256:IGRF14_SHA256,coordinateSystem:"WGS84 geodetic; east longitude; ellipsoidal height km" as const,evaluations}};
}
