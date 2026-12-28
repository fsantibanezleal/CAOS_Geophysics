import { describe, expect, it } from "vitest";
import { residualSpectrum } from "../api/magnetic-spectrum";
import type { MagneticRow } from "../api/magnetic-result";

function line(n: number): MagneticRow[] {
  return Array.from({ length: n }, (_, i) => ({ row: i, row_id: `r${i}`, group_id: "L",
    xyz_m: [i * 10, 0, i], usable: true, qc_reason: null, role: "development",
    observed_nT: [0], predicted_nT: [0], residual_nT: [Math.sin(2 * Math.PI * 4 * i / n)] }));
}
describe("horizontal residual periodogram", () => {
  it("locates a known sinusoid and conserves windowed variance", () => {
    const rows = line(32), result = residualSpectrum(rows, "L", 0);
    if ("reason" in result) throw new Error(result.reason);
    expect(result.frequencies[4]).toBeCloseTo(4 / 320);
    expect(result.power.indexOf(Math.max(...result.power))).toBe(4);
    const w = rows.map((_, i) => .5 - .5 * Math.cos(2 * Math.PI * i / 31));
    const variance = rows.reduce((s, r, i) => s + (w[i] * r.residual_nT![0]) ** 2, 0) / w.reduce((s, x) => s + x * x, 0);
    expect(result.power.reduce((s, x) => s + x, 0) / 320).toBeCloseTo(variance, 10);
  });
  it("refuses gaps, irregular spacing and missing values", () => {
    const rows = line(8);
    rows[3].row = 10;
    expect(residualSpectrum(rows, "L", 0)).toEqual({ reason: "spacing" });
    rows[3].row = 3; rows[3].xyz_m[0] += 1;
    expect(residualSpectrum(rows, "L", 0)).toEqual({ reason: "spacing" });
    rows[3].usable = false;
    expect(residualSpectrum(rows, "L", 0)).toEqual({ reason: "missing" });
  });
});
