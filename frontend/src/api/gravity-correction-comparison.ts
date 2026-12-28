import { correctGravity, type GravityInput, type GravityOptions, type GravityTarget } from "./gravity-local-corrections";

export type ComparisonRow = {
  id: string;
  latitude: number;
  longitude: number;
  surface: number;
  disturbance: number;
  corrected: number;
  delta: number;
  sigma: number;
  flagged: boolean;
};

/** Compare the canonical corrections on identical stations and assumptions. */
export function compareGravityCorrections(input: GravityInput[], options: GravityOptions, target: GravityTarget) {
  if (!input.length || input.length > 10000 ||
      (target !== "bouguer_disturbance" && target !== "terrain_adjusted_disturbance") ||
      (target === "terrain_adjusted_disturbance" && options.target !== target))
    throw new Error("Unsupported comparison.");
  const baseline = correctGravity(input, { ...options, target: "gravity_disturbance" });
  const corrected = correctGravity(input, { ...options, target });
  const rows: ComparisonRow[] = corrected.map((r, i) => ({
    id: r.id, latitude: r.latitude, longitude: r.longitude, surface: r.surface,
    disturbance: baseline[i].value, corrected: r.value, delta: r.value - baseline[i].value,
    sigma: r.sigma, flagged: r.flagged,
  }));
  if (rows.some(r => !Number.isFinite(r.delta))) throw new Error("Nonfinite comparison.");
  return { target, rows, minDelta: Math.min(...rows.map(r => r.delta)),
    maxDelta: Math.max(...rows.map(r => r.delta)), flaggedCount: rows.filter(r => r.flagged).length };
}
