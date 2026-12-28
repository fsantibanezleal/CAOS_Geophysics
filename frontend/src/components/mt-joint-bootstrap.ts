import type { MtBootstrap } from "../api/mt-contracts";

/** Empirical paired-draw diagnostics in log(rho / 1 ohm m) coordinates. */
export function mtJointBootstrap(bootstrap: Pick<MtBootstrap, "samples" | "successful_seeds">, model: number[]) {
  if (model.length !== 2 || model.some(v => !Number.isFinite(v) || v < 1 || v > 6000))
    throw new Error("Two bounded resistivity layers required");
  const { samples, successful_seeds: seeds } = bootstrap;
  if (samples.length !== seeds.length || samples.length > 40 || new Set(seeds).size !== seeds.length ||
      seeds.some(v => !Number.isInteger(v) || v < 0 || v > 4294967295))
    throw new Error("Invalid paired draw identities");
  const points = samples.map((row, i) => {
    if (row.length !== 2 || row.some(v => !Number.isFinite(v) || v < 1 || v > 6000))
      throw new Error("Invalid paired draw model");
    return { seed: seeds[i], rho: [row[0], row[1]] as const,
      log: [Math.log(row[0]), Math.log(row[1])] as const };
  });
  if (points.length < 2) return { points, covariance: null, correlation: null };
  const mean = [0, 1].map(j => points.reduce((s, p) => s + p.log[j], 0) / points.length);
  let xx = 0, yy = 0, xy = 0;
  for (const p of points) {
    const x = p.log[0] - mean[0], y = p.log[1] - mean[1];
    xx += x * x; yy += y * y; xy += x * y;
  }
  // Exact constant columns have undefined correlation, even if summation rounds the mean.
  const constant = [0, 1].some(j => points.every(p => p.log[j] === points[0].log[j]));
  return { points, covariance: constant ? 0 : xy / (points.length - 1),
    correlation: constant || xx === 0 || yy === 0 ? null : Math.max(-1, Math.min(1, xy / Math.sqrt(xx * yy))) };
}
