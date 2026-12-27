import { describe, expect, it } from "vitest";
import { correctGravity, parseGravityCsv } from "./gravity-local-corrections";
import { prepareBrowserSources } from "./gravity-source-bridge";

describe("corrected gravity source handoff",()=>{
  const options={target:"bouguer_disturbance" as const,uncertainty:"independent" as const,density:2670,densitySigma:0};
  const csv="station_id,latitude_deg,longitude_deg,receiver_height_m,surface_height_m,gravity_mgal,gravity_sigma_mgal,receiver_sigma_m,surface_sigma_m,latitude_sigma_deg\nA,45,1,1234,1200,980250,0.1,0.2,0.3,0.001\nB,45,2,1235,1200,980260,0.1,0.2,0.3,0.001";
  const rows=correctGravity(parseGravityCsv(csv),options);
  const geometry="station_id,easting_m,northing_m,partition,mask_reason\nB,100,200,holdout,\nA,0,0,train,";
  it("joins in correction order and retains ellipsoidal heights and propagated errors",()=>{
    const result=prepareBrowserSources(rows,options,geometry);
    expect(result.split("\n")[1]).toContain('"A","0","0","1234"');
    expect(result).toContain(String(rows[0].sigma));
  });
  it("refuses missing geometry, conservative bounds and shared error",()=>{
    expect(()=>prepareBrowserSources(rows,options,geometry.replace("B,100","C,100"))).toThrow(/match/);
    expect(()=>prepareBrowserSources(rows,{...options,uncertainty:"conservative"},geometry)).toThrow(/independent/);
    expect(()=>prepareBrowserSources(correctGravity(parseGravityCsv(csv),{...options,densitySigma:20}),options,geometry)).toThrow(/independent/);
  });
});
