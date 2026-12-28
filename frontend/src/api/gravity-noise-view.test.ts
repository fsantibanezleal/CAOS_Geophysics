import { describe, expect, it } from "vitest";
import { parseGravityNoiseView } from "./gravity-noise-view";

const hash = "a".repeat(64);
function packet() {
  return {
    schema: "geophysics.gravity-noise-view/v1", calibration_sha256: hash, refits_sha256: hash,
    seed: 20261008, beta_candidate: 1000, conditioning: "declared_gaussian_data_noise_fixed_recipe",
    fits: Array.from({ length: 32 }, (_, index) => ({ index, status: index ? "failed" : "converged",
      reason: "recorded", model_sha256: index ? null : hash })),
    active_cell_bounds_m: [[0, 1, 0, 1, -2, -1]], density_unit: "kg/m3",
    successful_count: 1, quantiles_successful_only: { p05: [-1], p50: [0], p95: [1] },
    posterior: false, coverage_calibrated: false, field_eligible: false,
  };
}
describe("gravity noise inspection", () => {
  it("accepts the matching calibration and retains failed fits", () => {
    expect(parseGravityNoiseView(packet(), hash).fits).toHaveLength(32);
  });
  it("rejects mismatched identity, false success counts and reversed intervals", () => {
    expect(() => parseGravityNoiseView(packet(), "b".repeat(64))).toThrow();
    expect(() => parseGravityNoiseView({ ...packet(), successful_count: 32 }, hash)).toThrow();
    expect(() => parseGravityNoiseView({ ...packet(),
      quantiles_successful_only: { p05: [2], p50: [0], p95: [1] } }, hash)).toThrow();
  });
});
