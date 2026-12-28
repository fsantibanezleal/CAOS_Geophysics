import { describe, expect, it } from "vitest";
import { correctMagneticField, magneticCorrectionHandoff, MAGNETIC_CORRECTION_COLUMNS } from "./magnetic-field-correction";

const header=MAGNETIC_CORRECTION_COLUMNS.join(",");
const row="10,20,L1,flight,100,1,50020,50003,50000,49980,1,2,2,4";
describe("magnetic reference correction",()=>{
  it("subtracts aligned base variation and main field and propagates independent errors",()=>{
    const result=correctMagneticField(header+"\n"+row,true);
    expect(result[0]).toMatchObject({diurnal_nt:3,corrected_total_nt:50017,anomaly_nt:37,sigma_nt:5});
    expect(magneticCorrectionHandoff(result)).toContain('"37"');
  });
  it("rejects unknown dependence, duplicate observations, missing references and invalid errors",()=>{
    expect(()=>correctMagneticField(header+"\n"+row,false)).toThrow(/independent/);
    expect(()=>correctMagneticField(header+"\n"+row+"\n"+row,true)).toThrow(/duplicate/);
    expect(()=>correctMagneticField(header+"\n"+row.replace("50000",""),true)).toThrow(/base_reference/);
    expect(()=>correctMagneticField(header+"\n"+row.replace(",1,2,2,4",",-1,2,2,4"),true)).toThrow(/negative/);
  });
});
