import { describe, expect, it } from "vitest";
import { fwiScheduleComparison } from "../api/fwi-schedule-comparison";

describe("terminal acoustic schedule comparison", () => {
  it("preserves signed differences and computes unweighted cell summaries", () => {
    const result = fwiScheduleComparison(new Float32Array([3, 7, 1]), new Float32Array([5, 4, 1]));
    expect(Array.from(result.difference)).toEqual([-2, 3, 0]);
    expect(result.mean).toBeCloseTo(1 / 3);
    expect(result.rms).toBeCloseTo(Math.sqrt(13 / 3));
    expect(result.maxAbsolute).toBe(3);
    expect(result.maxIndex).toBe(1);
  });
  it("rejects incompatible and nonfinite grids", () => {
    for (const [a,b] of [[[],[]], [[1],[1,2]], [[NaN],[1]], [[1],[Infinity]]])
      expect(() => fwiScheduleComparison(a,b)).toThrow();
  });
  it("returns zero for identical grids", () => {
    expect(fwiScheduleComparison([2,3],[2,3])).toMatchObject({mean:0,rms:0,maxAbsolute:0,maxIndex:0});
  });
});
