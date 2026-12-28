import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import data from "../../../docs/validation/mimir-heldout-paired-2026-12-13.json";
import { MimirComparison } from "../components/MimirComparison";
import { mimirSeedReceipt } from "../lib/mimir-comparison";

vi.mock("@fasl-work/caos-app-shell", async original => {
  const shell = await original<typeof import("@fasl-work/caos-app-shell")>();
  return { ...shell, useShellLang: () => "en" };
});
vi.mock("../components/ScientificPlots", () => ({
  Plot: ({ title, x, series }: { title: string; x: number[]; series: { values: number[] }[] }) =>
    createElement("div", { "data-title": title, "data-count": x.length, "data-values": JSON.stringify(series.map(s => s.values)) }),
}));

describe("paired MIMIR comparison", () => {
  it("retains all paired seeds and reports the physical time conversion", () => {
    const html = renderToStaticMarkup(createElement(MimirComparison));
    expect(html).toContain("Independent travel-time error");
    expect(html).toContain(String(data.benchmarks.layered.seed_rows[0].seed));
    expect(html).toContain(String(data.benchmarks.layered.seed_rows[0].mimir_test_fmm_rmse_s * 1000));
    expect(html).toContain("Five seeds give imprecise intervals");
  });
  it("keeps common seeds, finite metrics and positive resources in every benchmark", () => {
    for (const benchmark of Object.values(data.benchmarks)) {
      expect(benchmark.seed_rows).toHaveLength(5);
      expect(new Set(benchmark.seed_rows.map(r => r.seed)).size).toBe(5);
      for (const r of benchmark.seed_rows) {
        expect(r.mimir_test_fmm_rmse_s).toBeGreaterThan(0);
        expect(r.classical_test_fmm_rmse_s).toBeGreaterThan(0);
        expect(r.mimir_host_peak_rss_bytes).toBeGreaterThan(0);
      }
    }
  });
  it("exports exact paired observations with the source protocol and rejects unknown seeds", () => {
    const row = data.benchmarks.layered.seed_rows[2];
    const receipt = mimirSeedReceipt("layered", row.seed);
    expect(receipt.row).toEqual(row);
    expect(receipt.source).toEqual(data.source);
    expect(receipt.protocol).toEqual(data.protocol);
    expect(() => mimirSeedReceipt("layered", -1)).toThrow();
  });
});
