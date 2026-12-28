import { describe, expect, it } from "vitest";
import { compareGravityCorrections } from "./gravity-correction-comparison";
import { correctGravity, PLATE, type GravityInput, type GravityOptions } from "./gravity-local-corrections";

const rows: GravityInput[] = [
  { id: "A", latitude: 45, longitude: 1, receiver: 1250, surface: 1200,
    gravity: 980250, gravitySigma: 0.1, receiverSigma: 0.2, surfaceSigma: 0.3, latitudeSigma: 0.001 },
  { id: "B", latitude: 46, longitude: 2, receiver: 550, surface: 500,
    gravity: 980000, gravitySigma: 0.2, receiverSigma: 0.1, surfaceSigma: 0.2, latitudeSigma: 0.001 },
];
const options: GravityOptions = {
  target: "bouguer_disturbance", density: 2670, densitySigma: 10, uncertainty: "independent",
};

describe("M01 correction comparison", () => {
  it("compares canonical outputs on identical stations and preserves uncertainty", () => {
    const result = compareGravityCorrections(rows, options, "bouguer_disturbance");
    const baseline = correctGravity(rows, { ...options, target: "gravity_disturbance" });
    const corrected = correctGravity(rows, options);
    result.rows.forEach((r, i) => {
      expect(r.id).toBe(rows[i].id);
      expect(r.disturbance).toBe(baseline[i].value);
      expect(r.corrected).toBe(corrected[i].value);
      expect(r.sigma).toBe(corrected[i].sigma);
      expect(r.delta).toBeCloseTo(-PLATE * options.density * rows[i].surface, 8);
    });
    expect(result.minDelta).toBe(result.rows[0].delta);
    expect(result.maxDelta).toBe(result.rows[1].delta);
  });

  it("uses supplied orthometric and terrain terms only when declared", () => {
    const input = rows.map(r => ({ ...r, geoid: 30, geoidSigma: 0.2, terrainAddition: 2, terrainSigma: 0.1 }));
    const terrain: GravityOptions = { ...options, target: "terrain_adjusted_disturbance",
      heightDatum: "orthometric", geoidModel: "Control", uncertainty: "conservative",
      terrain: { density: 2670, sourceSha256: "a".repeat(64), method: "Control" } };
    const result = compareGravityCorrections(input, terrain, "terrain_adjusted_disturbance");
    expect(result.rows[0].delta).toBeCloseTo(2 - PLATE * 2670 * 1230, 8);
    expect(result.rows[0].sigma).toBe(correctGravity(input, terrain)[0].sigma);
    expect(() => compareGravityCorrections(rows, options, "terrain_adjusted_disturbance")).toThrow();
    expect(() => compareGravityCorrections(rows, terrain, "terrain_adjusted_disturbance")).toThrow();
  });

  it("rejects empty, excessive and unsupported comparisons", () => {
    expect(() => compareGravityCorrections([], options, "bouguer_disturbance")).toThrow();
    expect(() => compareGravityCorrections(Array(10001).fill(rows[0]), options, "bouguer_disturbance")).toThrow();
    expect(() => compareGravityCorrections(rows, options, "gravity_disturbance")).toThrow();
  });
});
