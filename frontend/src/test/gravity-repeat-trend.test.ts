import { describe, expect, it } from "vitest";
import { gravityRepeatTrend } from "../science/gravity-repeat-trend";

const year=365.25*86400000;
const row=(i:number,g:number,s:number)=>({time_utc:new Date(Date.UTC(2000,0,1)+i*year).toISOString(),gravity_mgal:g,sigma_mgal:s});
describe("weighted gravity repeat trend",()=>{
  it("matches an independent weighted two-parameter calculation",()=>{
    const r=gravityRepeatTrend([row(0,100,1),row(1,102,2),row(2,101,1)])!;
    expect(r.slope).toBeCloseTo(.5,10);
    expect(r.fitted).toEqual([expect.closeTo(1/6,10),expect.closeTo(2/3,10),expect.closeTo(7/6,10)]);
    expect(r.chi2).toBeCloseTo(.5,10);
    expect(r.conditionalSlopeSigma).toBeCloseTo(Math.sqrt(.5),10);
    expect(r.degreesOfFreedom).toBe(1);
  });
  it("rejects singular times and invalid uncertainties",()=>{
    expect(gravityRepeatTrend([row(0,1,1),row(0,2,1)])).toBeNull();
    expect(gravityRepeatTrend([row(0,1,0),row(1,2,1)])).toBeNull();
    expect(gravityRepeatTrend([row(0,1,1)])).toBeNull();
  });
});
