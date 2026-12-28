import { describe, expect, it } from "vitest";
import { levelMagneticTies, leveledMagneticCsv, type MagneticCrossing } from "./magnetic-tie-leveling";

const crossing=(tie:string,difference:number,height=0):MagneticCrossing=>({
  line_a:"F",role_a:"flight",line_b:tie,role_b:"tie",easting_m:1,northing_m:2,
  value_a:100+difference,value_b:100,sensor_height_difference_a_minus_b_m:height
});
describe("constant tie-line leveling",()=>{
  it("refuses overflow in otherwise finite crossover values",()=>{
    const invalid={...crossing("T1",0),value_a:1e308,value_b:-1e308};
    expect(()=>levelMagneticTies([invalid,crossing("T2",0)],["F"],["T2"],0)).toThrow(/Nonfinite/);
  });
  it("fits training ties only and evaluates complete held-out ties",()=>{
    const fit=levelMagneticTies([crossing("T1",7),crossing("T2",7),crossing("T3",100)],["F"],["T2"],1);
    expect(fit.offsets[0]).toMatchObject({offset:53.5,trainingCount:2});
    expect(fit.validation).toMatchObject({supported:1,total:1,beforeRmse:7,afterRmse:46.5});
    const changed=levelMagneticTies([crossing("T1",7),crossing("T2",999),crossing("T3",100)],["F"],["T2"],1);
    expect(changed.offsets).toEqual(fit.offsets);
  });
  it("excludes height mismatch and refuses unsupported full-survey exports",()=>{
    const fit=levelMagneticTies([crossing("T1",7,3),crossing("T2",7)],["F"],["T2"],1);
    expect(fit.offsets[0].offset).toBeNull();
    expect(fit.validation.supported).toBe(0);
    expect(()=>leveledMagneticCsv([{line_id:"F",role:"flight",easting_m:0,northing_m:0,sensor_height_m:10,sample_order:0,value:107}],fit)).toThrow(/no training/);
  });
  it("exports corrected flight values and unchanged tie values",()=>{
    const fit=levelMagneticTies([crossing("T1",7),crossing("T2",8)],["F"],["T2"],0);
    const samples=["flight","tie"].map(role=>({line_id:role==="flight"?"F":"T1",role,easting_m:1,northing_m:2,sensor_height_m:10,sample_order:0,value:107}));
    expect(leveledMagneticCsv(samples,fit)).toContain('"F","flight","10","0","100"');
    expect(leveledMagneticCsv(samples,fit)).toContain('"T1","tie","10","0","107"');
  });
});
