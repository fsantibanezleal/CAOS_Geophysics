import { describe, expect, it } from "vitest";
import { gravityFitRecordedStateCount } from "../components/GravityL2ResultInstrument";

const fit = (states: number) => ({ trace: { models_kg_m3: { kind: "ndarray", shape: [states, 2] } } });

describe("M02 recorded fit/frame controls", () => {
  it("counts states from the selected development refit and each candidate fold", () => {
    const calibration = {
      final_solve: fit(7),
      candidates: [{ folds: [{ solve: fit(0) }, { solve: fit(2) }, { solve: fit(4) }] }],
    };
    expect(gravityFitRecordedStateCount(calibration, 24)).toBe(7);
    expect(gravityFitRecordedStateCount(calibration, 0)).toBe(0);
    expect(gravityFitRecordedStateCount(calibration, 1)).toBe(2);
    expect(gravityFitRecordedStateCount(calibration, 2)).toBe(4);
  });

  it("resolves indexed native fits and rejects an invalid fit selector", () => {
    const calibration = { final_solve: fit(1), candidates: [{ folds: [{ solve: 0 }] }], fits: [fit(3)] };
    expect(gravityFitRecordedStateCount(calibration, 0)).toBe(3);
    expect(() => gravityFitRecordedStateCount(calibration, 25)).toThrow(/outside 0\.\.24/);
  });
});
