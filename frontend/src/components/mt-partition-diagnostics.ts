import type { MtResult } from "../api/mt-contracts";

export type MtPartitionDiagnostic = {
  component: "xy" | "yx";
  partition: "training" | "heldout";
  count: number;
  componentWrms: number | null;
  worstIndex: number | null;
  worstFrequencyScore: number | null;
};

/** Display-only diagnostics on the returned final XY prediction and frozen mask.
 * YX observations are already sign-corrected by the MT result parser.
 */
export function mtPartitionDiagnostics(result: MtResult): MtPartitionDiagnostic[] {
  const inverse = result.inverse;
  if (!inverse) throw new Error("M05 has no inverse residual diagnostics");
  const predicted = inverse.methods["mt-lm"].predicted;
  const n = result.frequency_hz.length;
  if (!n || n > 512 || inverse.active.length !== n) throw new Error("Invalid MT partition");
  const rows: MtPartitionDiagnostic[] = [];
  for (const component of ["xy", "yx"] as const) {
    const observed = result.screen.observed[component];
    if ([observed.real, observed.imag, observed.sigma_real_imag_ohm,
      predicted.real, predicted.imag].some(a => a.length !== n)) throw new Error("Invalid MT response shape");
    for (const partition of ["training", "heldout"] as const) {
      let count = 0, norm = 0, worst = -1, worstIndex: number | null = null;
      for (let i = 0; i < n; i++) {
        if (typeof inverse.active[i] !== "boolean") throw new Error("Invalid MT partition mask");
        if (inverse.active[i] !== (partition === "training")) continue;
        const sigma = observed.sigma_real_imag_ohm[i];
        const real = (observed.real[i] - predicted.real[i]) / sigma;
        const imag = (observed.imag[i] - predicted.imag[i]) / sigma;
        const magnitude = Math.hypot(real, imag);
        if (!(sigma > 0) || !Number.isFinite(sigma) || !Number.isFinite(magnitude))
          throw new Error("Invalid MT residual");
        norm = Math.hypot(norm, magnitude);
        if (!Number.isFinite(norm)) throw new Error("MT residual overflow");
        count++;
        if (magnitude > worst) { worst = magnitude; worstIndex = i; }
      }
      rows.push({ component, partition, count, componentWrms: count ? norm / Math.sqrt(2 * count) : null,
        worstIndex, worstFrequencyScore: count ? worst / Math.SQRT2 : null });
    }
  }
  return rows;
}
