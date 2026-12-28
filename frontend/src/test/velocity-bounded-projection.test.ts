import { describe, expect, it } from "vitest";
import { projectVelocitySlowness } from "../api/velocity-bounded-projection";
import { calculateBoundedProjection, calculateM12PhysicsInBrowser, calculateVelocityInBrowser, parseVelocityRequest } from "../api/velocity-browser";
import oracle from "./velocity-projection-oracle.json";

describe("box-feasible ray-nullspace projection", () => {
  it("adversarial: matches independently solved SciPy constrained quadratic controls", () => {
    for (const control of oracle) {
      const rows = control.matrix.map(row => row.map((length, i): [number, number] => [i, length]));
      const result = projectVelocitySlowness(control.base, control.learned, rows);
      result.velocity.forEach((v, i) => expect(Math.abs(1/v-control.slowness[i])).toBeLessThan(2e-10));
      expect(result.diagnostics.max_ray_change_s).toBeLessThan(1e-9);
    }
  });
  it("matches the analytic two-cell projection and preserves the ray sum", () => {
    const result = projectVelocitySlowness([2000, 2000], [1800, 2500], [[[0, 1], [1, 1]], [[0, 2], [1, 2]]]);
    const expected = ((1/1800 - 1/2000) - (1/2500 - 1/2000)) / 2;
    expect(1/result.velocity[0]).toBeCloseTo(1/2000 + expected, 12);
    expect(1/result.velocity[1]).toBeCloseTo(1/2000 - expected, 12);
    expect(result.diagnostics.rank).toBe(1);
    expect(result.diagnostics.max_ray_change_s).toBeLessThan(1e-12);
  });
  it("respects active bounds and rejects invalid operators", () => {
    const result = projectVelocitySlowness([1400, 4000], [1400, 1400], [[[0, 1], [1, 1]]]);
    expect(result.velocity.every(v => v >= 1400 && v <= 4000)).toBe(true);
    expect(1/result.velocity[0] + 1/result.velocity[1]).toBeCloseTo(1/1400 + 1/4000, 12);
    expect(() => projectVelocitySlowness([2000], [2000], [[[2, 1]]])).toThrow();
    expect(() => projectVelocitySlowness([2000], [NaN], [])).toThrow();
  });
  it("forwards the projected field using the original supplied rays", async () => {
    const request = parseVelocityRequest(new TextEncoder().encode(JSON.stringify({
      schema: "geophysics.velocity-user-data/v1", id: "projection-test",
      source: { citation: "Authored control", rights: "CC0", scope: "synthetic-control" },
      frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" },
      ray_ids: Array.from({length: 8}, (_,i) => `r${i}`),
      rays_m: Array.from({length: 8}, (_,i) => [0, i*50, 800, 800-i*50]),
      times_s: Array(8).fill(0.4), sigma_s: Array(8).fill(0.001), lambda: 100,
    })));
    const result = calculateVelocityInBrowser(request);
    result.learned = await calculateM12PhysicsInBrowser(request, async () => new Float32Array(256).fill(2100),
      { checkpointSha256: "a".repeat(64), onnxSha256: "b".repeat(64) });
    const projected = calculateBoundedProjection(result);
    expect(projected.predicted_s).toHaveLength(8);
    projected.predicted_s.forEach((v, i) => expect(Math.abs(v-result.predicted_s[i])).toBeLessThan(1e-8));
    expect(projected.velocity_m_s.flat().every(v => v >= 1400 && v <= 4000)).toBe(true);
  });
});
