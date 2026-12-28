import { describe, expect, it } from "vitest";
import { calculateM12ResidualV31InBrowser, calculateVelocityInBrowser, velocityPhysicsFeatures, velocityResidualV31Baseline, type VelocityRequest } from "../api/velocity-browser";
import controls from "./velocity-v31-controls.json";

function request(control: typeof controls[number]): VelocityRequest {
  return { schema: "geophysics.velocity-user-data/v1", id: control.name,
    source: { citation: "Independent NumPy control", rights: "CC0", scope: "synthetic-control" },
    frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" },
    ray_ids: control.rays.map((_, i) => `r${i}`), rays_m: control.rays, times_s: control.times,
    sigma_s: control.times.map(() => 0.001), lambda: 10 };
}

describe("M12 v3.1 browser scientific adapter", () => {
  it("matches independent NumPy clipped inverse and physical features, including active bounds", () => {
    for (const control of controls) {
      const q = request(control), baseline = velocityResidualV31Baseline(q), features = velocityPhysicsFeatures(q).tensor;
      baseline.velocity_m_s.flat().forEach((v, i) => expect(Math.abs(v - control.baseline[i])).toBeLessThan(2e-7));
      control.feature_indices.forEach((cell, i) => {
        expect(Math.abs(features[cell] - control.physical[0][i])).toBeLessThan(2e-6);
        expect(Math.abs(features[256 + cell] - control.physical[1][i])).toBeLessThan(2e-7);
      });
      expect(baseline.lambda).toBe(100);
      expect(baseline.assumed_sigma_s).toBe(0.01);
    }
  });
  it("uses the fixed comparator as channel zero and preserves its original ray times", async () => {
    const q = request(controls[0]), result = calculateVelocityInBrowser(q);
    let input: Float32Array | undefined;
    await calculateM12ResidualV31InBrowser(result, async features => {
      input = features;
      return Float32Array.from({ length: 256 }, (_, i) => 1900 + i);
    }, { checkpointSha256: "checkpoint", onnxSha256: "model" });
    expect(input?.length).toBe(768);
    expect(input?.[0]).toBeCloseTo((Math.fround(result.residual_v31_baseline!.velocity_m_s[0][0]) - 2008.75) / 400, 6);
    expect(result.residual_v31?.method).toBe("M12 residual-v3.1 CNN");
    expect(result.residual_v31_projected?.diagnostics.max_ray_change_s).toBeLessThan(1e-8);
    expect(result.residual_v31_baseline?.velocity_m_s).not.toEqual(result.velocity_m_s);
  });
  it("rejects nonphysical model output", async () => {
    const result = calculateVelocityInBrowser(request(controls[0]));
    await expect(calculateM12ResidualV31InBrowser(result, async () => new Float32Array(256),
      { checkpointSha256: "x", onnxSha256: "y" })).rejects.toThrow();
    expect(result.residual_v31).toBeUndefined();
  });
});
