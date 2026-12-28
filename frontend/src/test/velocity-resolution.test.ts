import { describe, expect, it } from "vitest";
import { calculateVelocityInBrowser, type VelocityRequest } from "../api/velocity-browser";

const survey = (): VelocityRequest => ({ schema: "geophysics.velocity-user-data/v1", id: "resolution-control",
  source: { citation: "Authored horizontal rays", rights: "CC0", scope: "synthetic-control" },
  frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" },
  ray_ids: Array.from({ length: 8 }, (_, i) => `r${i}`),
  rays_m: Array.from({ length: 8 }, () => [0, 25, 800, 25]),
  times_s: Array(8).fill(800 / 2008.75), sigma_s: Array(8).fill(.001), lambda: 100 });

describe("first-arrival resolution", () => {
  it("matches a finite perturbation of the forward data on the same free face", () => {
    const q = survey(), baseline = calculateVelocityInBrowser(q, 0), epsilon = 1e-8;
    const changed = calculateVelocityInBrowser({ ...q, times_s: q.times_s.map(t => t + 50 * epsilon) });
    const response = baseline.point_spread!.response.flat();
    expect(baseline.point_spread!.active_cells).toBe(0);
    for (let i = 0; i < 256; i++) {
      const delta = (1 / changed.velocity_m_s.flat()[i] - 1 / baseline.velocity_m_s.flat()[i]) / epsilon;
      expect(Math.abs(delta - response[i])).toBeLessThan(1e-7);
    }
    expect(baseline.point_spread!.diagonal).toBe(response[0]);
  });
  it("rejects invalid target indices", () => {
    for (const cell of [-1, 256, .5, NaN]) expect(() => calculateVelocityInBrowser(survey(), cell)).toThrow();
  });
});
