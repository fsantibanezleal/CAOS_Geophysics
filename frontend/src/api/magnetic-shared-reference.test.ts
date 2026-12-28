import { describe, expect, it } from "vitest";
import { correctMagneticField, MAGNETIC_CORRECTION_COLUMNS } from "./magnetic-field-correction";
import { sharedBaseReference } from "./magnetic-shared-reference";

describe("shared magnetic base uncertainty",()=>{
  const rows=correctMagneticField(MAGNETIC_CORRECTION_COLUMNS.join(",")+"\n"+[
    "0,0,F,flight,10,0,50010,50000,50000,50000,1,1,2,1",
    "1,0,F,flight,10,1,50012,50000,50000,50000,1,1,2,1"
  ].join("\n"),true);
  it("retains the common reference variance in the mean",()=>{
    const v=sharedBaseReference(rows);
    expect(v.mean_nt).toBe(11);
    expect(v.shared_mean_sigma_nt).toBeCloseTo(Math.sqrt(5.5));
    expect(v.incorrectly_independent_mean_sigma_nt).toBeCloseTo(Math.sqrt(3.5));
  });
  it("rejects unequal reference declarations",()=>{
    expect(()=>sharedBaseReference([rows[0],{...rows[1],base_reference_nt:49999}])).toThrow();
  });
});
