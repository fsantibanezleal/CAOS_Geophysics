import { describe, expect, it } from "vitest";
import type { VelocityRequest } from "../api/velocity-browser";
import { calculateVelocityInBrowser } from "../api/velocity-browser";
import { velocityTradeoff } from "../api/velocity-tradeoff";

const q: VelocityRequest = { schema: "geophysics.velocity-user-data/v1", id: "tradeoff", source: { citation: "Control", rights: "CC0", scope: "synthetic-control" },
  frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" }, lambda: 100,
  ray_ids: Array.from({ length: 8 }, (_, i) => `r${i}`), rays_m: Array.from({ length: 8 }, (_, i) => [0, i*50, 800, i*50]),
  times_s: Array.from({ length: 8 }, (_, i) => .37 + .005*Math.sin(i)), sigma_s: Array(8).fill(.001) };

describe("regularization trade-off", () => {
  it("adversarial: uses independent solves with the same picks and exposes the data-fit/roughness tradeoff", () => {
    const points = velocityTradeoff(q).points;
    expect(points.map(p => p.lambda)).toEqual([1,10,100,1000,10000]);
    for (const p of points) {
      expect(p.data_chi_square).toBe(calculateVelocityInBrowser({ ...q, lambda: p.lambda }).metrics.data_chi_square);
      expect(p.kkt_relative).toBeLessThanOrEqual(1e-9);
    }
    for (let i=1;i<points.length;i++) {
      expect(points[i].roughness).toBeLessThanOrEqual(points[i-1].roughness + 1e-9);
      expect(points[i].data_chi_square).toBeGreaterThanOrEqual(points[i-1].data_chi_square - 1e-9);
    }
  });
});
