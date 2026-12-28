import { describe, expect, it } from "vitest";
import { correctGravity, parseGravityCsv, PLATE } from "./gravity-local-corrections";
import { commonDensityCovariance, prepareBrowserSources } from "./gravity-source-bridge";
import { validateSourceCovariance } from "./gravity-equivalent-sources";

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
  it("propagates a shared density once, retaining marginal SDs and station order",()=>{
    const input=Array.from({length:20},(_,i)=>({...parseGravityCsv(csv)[0],id:`s${i}`,surface:100+i*10,receiver:500}));
    const opts={...options,densitySigma:25}, corrected=correctGravity(input,opts);
    const cov=commonDensityCovariance(corrected,opts,"  Density survey  ");
    expect(cov.citation).toBe("Density survey");
    const stations=corrected.map(r=>({id:r.id,x:0,y:0,z:0,value:r.value,sigma:r.sigma,partition:"train" as const}));
    expect(()=>validateSourceCovariance(stations,cov)).not.toThrow();
    for(let i=0;i<20;i++){
      expect(cov.matrix[i][i]).toBeCloseTo(corrected[i].sigma**2,12);
      for(let j=0;j<i;j++)expect(cov.matrix[i][j]).toBeCloseTo(PLATE**2*input[i].surface*input[j].surface*25**2,12);
    }
    const geo=["station_id,easting_m,northing_m,partition,mask_reason",...input.map((r,i)=>`${r.id},${i},${i*i},${i<3?"holdout":"train"},`)].join("\n");
    expect(()=>prepareBrowserSources(corrected,opts,geo,cov)).not.toThrow();
    expect(()=>prepareBrowserSources(corrected,opts,geo,{...cov,stationIds:[...cov.stationIds].reverse()})).toThrow(/station-ordered/);
    expect(()=>commonDensityCovariance(corrected,opts,"")).toThrow(/reference/);
    expect(()=>commonDensityCovariance(corrected.map(r=>({...r,geoidSigma:1})),opts,"reference")).toThrow(/geoid/);
  });
});
