import { describe, expect, it } from "vitest";
import { correctMagneticField, MAGNETIC_CORRECTION_COLUMNS } from "./magnetic-field-correction";
import { magneticCorrectionDeclaration, magneticCorrectionUncertainty } from "./magnetic-correction-lineage";

describe("source declarations for magnetic reference correction", () => {
  it("requires a pre-correction total field and aligned references", () => {
    expect(magneticCorrectionDeclaration("compensated", true).operations).toEqual(["subtract base departure", "subtract main field"]);
    for (const state of ["", "diurnal-corrected", "anomaly", "levelled"] as const)
      expect(() => magneticCorrectionDeclaration(state, true)).toThrow();
    expect(() => magneticCorrectionDeclaration("compensated", false)).toThrow(/aligned/);
  });

  it("propagates a common reference without averaging away its variance", () => {
    const csv = [MAGNETIC_CORRECTION_COLUMNS.join(","),
      "10,20,L1,flight,100,1,50020,50003,50000,49980,1,2,2,4",
      "11,20,L1,flight,100,2,50030,50003,50000,49980,1,2,2,4"].join("\n");
    const rows = correctMagneticField(csv, true);
    const shared = magneticCorrectionUncertainty(rows, true)!;
    expect(rows.map(r => r.anomaly_nt)).toEqual([37, 47]);
    expect(shared.mean_nt).toBe(42);
    expect(shared.shared_mean_sigma_nt).toBeCloseTo(Math.sqrt(14.5));
    expect(shared.incorrectly_independent_mean_sigma_nt).toBeCloseTo(Math.sqrt(12.5));
    expect(magneticCorrectionUncertainty(rows, false)).toBeNull();
    expect(() => magneticCorrectionUncertainty([rows[0], { ...rows[1], base_reference_nt: 49999 }], true)).toThrow();
  });
});
