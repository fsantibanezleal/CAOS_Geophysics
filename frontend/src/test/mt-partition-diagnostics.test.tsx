import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import actual from "./fixtures/mt-actual.json";
import { parseMtResult } from "../api/mt-contracts";
import { mtPartitionDiagnostics } from "../components/mt-partition-diagnostics";
import { MtPartitionDiagnostics } from "../components/MtPartitionDiagnostics";

describe("M06 frozen-partition residual inspection", () => {
  it("reproduces returned XY scores and preserves the unfitted YX score", () => {
    const r = parseMtResult(actual.m06), metrics = r.inverse!.methods["mt-lm"].metrics;
    const rows = mtPartitionDiagnostics(r);
    expect(rows.map(v => [v.component, v.partition])).toEqual([
      ["xy", "training"], ["xy", "heldout"], ["yx", "training"], ["yx", "heldout"]
    ]);
    expect(rows[0].componentWrms).toBeCloseTo(metrics.active_component_wrms, 10);
    expect(rows[1].componentWrms).toBeCloseTo(metrics.withheld_component_wrms, 10);
    const combined = Math.sqrt((rows[2].count * rows[2].componentWrms! ** 2 +
      rows[3].count * rows[3].componentWrms! ** 2) / (rows[2].count + rows[3].count));
    expect(combined).toBeCloseTo(metrics.other_component_wrms, 10);
    expect(rows[0].count + rows[1].count).toBe(r.frequency_hz.length);
  });

  it("ranks standardized complex residuals within each partition", () => {
    const r = parseMtResult(structuredClone(actual.m06)), inv = r.inverse!, m = inv.methods["mt-lm"];
    inv.active = r.frequency_hz.map((_, i) => i === 0);
    for (const c of ["xy", "yx"] as const) {
      r.screen.observed[c].real = r.frequency_hz.map((_, i) => m.predicted.real[i]);
      r.screen.observed[c].imag = r.frequency_hz.map((_, i) => m.predicted.imag[i]);
      r.screen.observed[c].sigma_real_imag_ohm = r.frequency_hz.map(() => 2);
    }
    r.screen.observed.xy.real[0] += 6;
    r.screen.observed.xy.imag[0] += 8;
    r.screen.observed.yx.real[2] -= 10;
    const rows = mtPartitionDiagnostics(r);
    expect(rows[0].componentWrms).toBeCloseTo(5 / Math.sqrt(2));
    expect(rows[0].worstIndex).toBe(0);
    expect(rows[3].worstIndex).toBe(2);
    expect(rows[3].worstFrequencyScore).toBeCloseTo(5 / Math.sqrt(2));
    inv.active.fill(true);
    expect(mtPartitionDiagnostics(r)[1]).toMatchObject({ count: 0, componentWrms: null, worstIndex: null });
    r.screen.observed.xy.sigma_real_imag_ohm[0] = 0;
    expect(() => mtPartitionDiagnostics(r)).toThrow();
  });

  it("renders both language views and refuses QC-only results", () => {
    const r = parseMtResult(actual.m06);
    expect(renderToStaticMarkup(<MtPartitionDiagnostics result={r} es={false} onInspect={() => {}} />))
      .toContain("Residuals by component and partition");
    expect(renderToStaticMarkup(<MtPartitionDiagnostics result={r} es onInspect={() => {}} />))
      .toContain("Residuos por componente y partición");
    expect(() => mtPartitionDiagnostics(parseMtResult(actual.m05))).toThrow();
  });
});
