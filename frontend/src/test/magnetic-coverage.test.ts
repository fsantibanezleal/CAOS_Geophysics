import { describe, expect, it } from "vitest";
import { coverageClass, coverageProjection, coverageRows } from "../api/magnetic-coverage";
import type { MagneticRow } from "../api/magnetic-result";

const row = (n: number, x: number, y: number, role: MagneticRow["role"], usable = true): MagneticRow => ({
  row: n, row_id: `R${n}`, group_id: "line", xyz_m: [x, y, 0], role, usable,
  qc_reason: usable ? null : "masked", observed_nT: [1], predicted_nT: usable ? [0] : null, residual_nT: usable ? [1] : null,
});

describe("M04 acquisition coverage", () => {
  it("retains excluded original identities independently of their partition", () => {
    const rows = [row(0, 0, 0, "development"), row(1, 2, 0, "outer"), row(2, 0, 1, "outer", false)];
    expect(rows.map(coverageClass)).toEqual(["development", "outer", "excluded"]);
    expect(coverageRows(rows, "excluded").map(r => r.row_id)).toEqual(["R2"]);
    expect(coverageRows(rows, "all")).toBe(rows);
  });
  it("uses equal physical scales and handles coincident or empty geometry", () => {
    const rows = [row(0, 100, 200, "development"), row(1, 110, 210, "outer")];
    const p = coverageProjection(rows)!;
    expect(p.x(110) - p.x(100)).toBeCloseTo(p.y(200) - p.y(210));
    expect(coverageProjection([])).toBeNull();
    const same = coverageProjection([rows[0]])!;
    expect(same.x(100)).toBe(395); expect(same.y(200)).toBe(155);
  });
});
