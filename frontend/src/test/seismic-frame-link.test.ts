import { describe, expect, it } from "vitest";
import { waveFrameSample } from "../lib/seismic-frame-link";

describe("stored wavefield to receiver time linkage", () => {
  it("uses physical seconds across different sampling intervals", () => {
    expect(waveFrameSample(16, 0.024, 0.004, 384)).toBe(96);
    expect(waveFrameSample(3, 0.025, 0.01, 100)).toBe(8);
    expect(waveFrameSample(0, 0.024, 0.004, 384)).toBe(0);
  });
  it("bounds the last sample and rejects invalid metadata", () => {
    expect(waveFrameSample(100, 0.024, 0.004, 20)).toBe(19);
    expect(waveFrameSample(1, 0, 0.004, 20)).toBeNull();
    expect(waveFrameSample(1, 0.024, NaN, 20)).toBeNull();
    expect(waveFrameSample(-1, 0.024, 0.004, 20)).toBeNull();
    expect(waveFrameSample(1, 0.024, 0.004, 0)).toBeNull();
  });
});
