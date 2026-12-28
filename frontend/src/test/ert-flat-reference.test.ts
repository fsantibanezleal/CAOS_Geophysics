import { describe, expect, it } from "vitest";
import { flatErtReceipt, flatErtReference } from "../api/ert-flat-reference";

describe("horizontal ERT reference", () => {
  it("matches the Wenner analytic factor for normal and reciprocal arrays", () => {
    const rows = flatErtReference([[0, 8], [2, 0], [4, 17], [6, -4]], [[0, 3, 1, 2], [1, 2, 0, 3]], [2, -3]);
    expect(rows[0].factor_m).toBeCloseTo(4 * Math.PI, 12);
    expect(rows[1].factor_m).toBeCloseTo(4 * Math.PI, 12);
    expect(rows[0].apparent_ohm_m).toBeCloseTo(8 * Math.PI, 12);
    expect(rows[1].apparent_ohm_m).toBeCloseTo(-12 * Math.PI, 12);
    expect(flatErtReceipt(rows)).toMatchObject({ topography_used: false, inversion_performed: false, rows });
  });
  it("uses actual horizontal distances for nonuniform spacing", () => {
    const [row] = flatErtReference([[0, 0], [2, 0], [5, 0], [9, 0]], [[0, 3, 1, 2]], [1]);
    expect(row.factor_m).toBeCloseTo(2 * Math.PI / (57 / 140), 12);
    expect(row).toMatchObject({ midpoint_m: 4.5, ab_span_m: 9, status: "computed" });
  });
  it("retains invalid rows and rejects inconsistent dimensions", () => {
    const rows = flatErtReference([[0, 0], [1, 0], [2, 0], [3, 0]],
      [[0, 0, 1, 2], [3, 0, 1, 2], [0, 3, 1, 2]], [1, 1, Infinity]);
    expect(rows.map(r => r.status)).toEqual(["invalid-geometry", "invalid-geometry", "nonfinite"]);
    expect(rows.every(r => r.factor_m === null && r.apparent_ohm_m === null)).toBe(true);
    expect(() => flatErtReference([], [[0, 1, 2, 3]], [])).toThrow();
  });
});
