import { describe, expect, it } from "vitest";
import { analyticSignalProfile, fitAnalyticSignalSourceShape } from "../api/magnetic-profile-methods";

describe("Frenchman 1D Fourier analytic-signal profile diagnostic", () => {
  it("adversarial: recovers ideal 2D contact and thin-sheet absolute separations from their distinct analytic-signal shapes", () => {
    const spacing = 2, center = 0.2, depth = 28, distance = Array.from({ length: 31 }, (_, i) => (i - 15) * spacing);
    const contact = distance.map(x => 9 + 120 / Math.sqrt(depth ** 2 + (x - center) ** 2));
    const sheet = distance.map(x => 4 + 4000 / (depth ** 2 + (x - center) ** 2));
    const contactFit = fitAnalyticSignalSourceShape(distance, contact, 15, 31, spacing, "contact");
    const sheetFit = fitAnalyticSignalSourceShape(distance, sheet, 15, 31, spacing, "sheet");
    const wrongContactShape = fitAnalyticSignalSourceShape(distance, contact, 15, 31, spacing, "sheet");
    const wrongSheetShape = fitAnalyticSignalSourceShape(distance, sheet, 15, 31, spacing, "contact");
    expect(contactFit.absoluteVerticalSeparationM).toBeCloseTo(depth, 0);
    expect(sheetFit.absoluteVerticalSeparationM).toBeCloseTo(depth, 0);
    expect(contactFit.normalizedRmse).toBeLessThan(0.005);
    expect(sheetFit.normalizedRmse).toBeLessThan(0.005);
    expect(contactFit.fittedCenterM).toBeCloseTo(center, 1);
    expect(sheetFit.fittedCenterM).toBeCloseTo(center, 1);
    expect(contactFit.rSquared).toBeGreaterThan(wrongContactShape.rSquared);
    expect(sheetFit.rSquared).toBeGreaterThan(wrongSheetShape.rSquared);
    expect(contactFit.boundaryLimited || sheetFit.boundaryLimited).toBe(false);

    const scaledSpacing = spacing * 1_000, scaledDepth = depth * 1_000;
    const scaledDistance = distance.map(value => value * 1_000);
    const lowMagnitude = scaledDistance.map(x => 9e-12 + 120e-12 / Math.sqrt(scaledDepth ** 2 + (x - center * 1_000) ** 2));
    const scaledFit = fitAnalyticSignalSourceShape(scaledDistance, lowMagnitude, 15, 31, scaledSpacing, "contact");
    expect(scaledFit.absoluteVerticalSeparationM! / 1_000).toBeCloseTo(depth, 0);
  });

  it("adversarial: does not return a separation for flat, edge-truncated, or explicitly missing local windows", () => {
    const distance = Array.from({ length: 41 }, (_, i) => i * 5);
    const flat = distance.map(() => 3);
    const missing: Array<number | null> = distance.map(x => 200 / Math.sqrt(400 + (x - 100) ** 2));
    missing[19] = null;
    const flatFit = fitAnalyticSignalSourceShape(distance, flat, 20, 31, 5, "contact");
    const edgeFit = fitAnalyticSignalSourceShape(distance, flat, 3, 31, 5, "sheet");
    const gapFit = fitAnalyticSignalSourceShape(distance, missing, 20, 31, 5, "contact");
    expect(flatFit.absoluteVerticalSeparationM).toBeNull();
    expect(flatFit.rSquared).toBe(0);
    expect(edgeFit.absoluteVerticalSeparationM).toBeNull();
    expect(gapFit.absoluteVerticalSeparationM).toBeNull();
    expect(gapFit.boundaryLimited).toBe(true);
    expect(() => fitAnalyticSignalSourceShape(distance, flat, 20, 8, 5, "contact")).toThrow("odd window");
  });

  it("adversarial: verifies harmonic analytic amplitude and upward-continuation attenuation", () => {
    const n = 2048, spacing = 4, wavelength = 256, height = 20, amplitude = 500;
    const distance = Array.from({ length: n }, (_, i) => i * spacing);
    const field = distance.map(x => amplitude * Math.cos(2 * Math.PI * x / wavelength));
    const result = analyticSignalProfile(distance, field, height, 31);
    const expected = amplitude * (2 * Math.PI / wavelength) * Math.exp(-2 * Math.PI * height / wavelength);
    const interior = result.amplitudeNtPerM.slice(500, 1500).filter((x): x is number => x !== null);
    expect(interior.length).toBe(1000);
    expect(interior.reduce((sum, x) => sum + x, 0) / interior.length).toBeCloseTo(expected, 3);
    expect(Math.max(...interior.map(x => Math.abs(x - expected)))).toBeLessThan(expected * 0.002);
    expect(result.amplitudeNtPerM[0]).toBeNull();
    expect(result.peaks.length).toBeGreaterThan(0);
  });

  it("resamples irregular measured distances without altering the source array", () => {
    const n = 1024, distance = Array.from({ length: n }, (_, i) => 3 * i + 0.18 * Math.sin(i / 11));
    const field = distance.map(x => 20 * Math.cos(2 * Math.PI * x / 192));
    const result = analyticSignalProfile(distance, field, 0, 9);
    expect(result.distanceM[0]).toBe(distance[0]);
    expect(result.distanceM.at(-1)).toBeCloseTo(distance.at(-1)!, 12);
    expect(result.distanceM.slice(1).every((x, i) => Math.abs((x - result.distanceM[i]) - result.sampleSpacingM) < 1e-9)).toBe(true);
    const interior = result.amplitudeNtPerM.slice(300, 700).filter((x): x is number => x !== null);
    const expected = 20 * (2 * Math.PI / 192);
    expect(interior.reduce((sum, x) => sum + x, 0) / interior.length).toBeCloseTo(expected, 2);
  });

  it("adversarial: never bridges a missing sample and keeps segment edges unsupported", () => {
    const distance = Array.from({ length: 128 }, (_, i) => i * 2);
    const field: Array<number | null> = distance.map(x => Math.sin(x / 7));
    field[63] = null;
    const result = analyticSignalProfile(distance, field, 0, 5);
    expect(result.amplitudeNtPerM.slice(0, 63).every(x => x === null)).toBe(false);
    expect(result.amplitudeNtPerM[63]).toBeNull();
    expect(result.amplitudeNtPerM.slice(64).every(x => x === null)).toBe(false);
    expect(result.amplitudeNtPerM[62]).toBeNull();
    expect(result.amplitudeNtPerM[64]).toBeNull();
  });

  it("adversarial: excludes both repeated-station rows, splits support, and rejects invalid settings", () => {
    const distance = Array.from({ length: 96 }, (_, i) => i);
    const field = distance.map(i => 20 * Math.cos(2 * Math.PI * i / 24));
    const repeatedDistance = distance.map((x, i) => i === 48 ? distance[47] : x);
    const result = analyticSignalProfile(repeatedDistance, field, 0, 3);
    expect(result.amplitudeNtPerM[47]).toBeNull();
    expect(result.amplitudeNtPerM[48]).toBeNull();
    expect(result.amplitudeNtPerM.slice(0, 47).some(value => value !== null)).toBe(true);
    expect(result.amplitudeNtPerM.slice(49).some(value => value !== null)).toBe(true);
    expect(() => analyticSignalProfile(distance.map((x, i) => i === 32 ? x - 2 : x), field, 0)).toThrow("nondecreasing");
    expect(() => analyticSignalProfile(distance, field, 0, 8)).toThrow("odd integer");
    expect(() => analyticSignalProfile(distance, field.map((x, i) => i === 12 ? null : x), 0)).not.toThrow();
  });
});
