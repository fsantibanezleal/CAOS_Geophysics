export type GravityNoiseView = {
  schema: "geophysics.gravity-noise-view/v1";
  calibration_sha256: string;
  refits_sha256: string;
  seed: number;
  beta_candidate: number;
  conditioning: string;
  fits: { index: number; status: string; reason: string; model_sha256: string | null }[];
  active_cell_bounds_m: number[][];
  density_unit: "kg/m3";
  successful_count: number;
  quantiles_successful_only: { p05: number[]; p50: number[]; p95: number[] } | null;
  posterior: false; coverage_calibrated: false; field_eligible: false;
};

export function parseGravityNoiseView(value: unknown, calibrationHash: unknown): GravityNoiseView {
  const fail = (): never => { throw new Error("Invalid or mismatched gravity noise inspection"); };
  if (!value || typeof value !== "object" || Array.isArray(value)) return fail();
  const p = value as GravityNoiseView;
  const hash = (x: unknown) => typeof x === "string" && /^[a-f0-9]{64}$/.test(x);
  const finite = (x: unknown) => typeof x === "number" && Number.isFinite(x);
  if (p.schema !== "geophysics.gravity-noise-view/v1" || !hash(p.calibration_sha256) ||
      p.calibration_sha256 !== calibrationHash || !hash(p.refits_sha256) ||
      p.seed !== 20261008 || !finite(p.beta_candidate) ||
      p.conditioning !== "declared_gaussian_data_noise_fixed_recipe" ||
      p.density_unit !== "kg/m3" || p.posterior !== false ||
      p.coverage_calibrated !== false || p.field_eligible !== false) return fail();
  if (!Array.isArray(p.fits) || p.fits.length !== 32 || p.fits.some((f, i) =>
    !f || f.index !== i || typeof f.status !== "string" || typeof f.reason !== "string" ||
    (f.model_sha256 !== null && !hash(f.model_sha256)) || (f.status === "converged" && !hash(f.model_sha256)))) return fail();
  if (!Array.isArray(p.active_cell_bounds_m) || !p.active_cell_bounds_m.length ||
      p.active_cell_bounds_m.length > 4096 || p.active_cell_bounds_m.some(b =>
        !Array.isArray(b) || b.length !== 6 || !b.every(finite) ||
        b[0] >= b[1] || b[2] >= b[3] || b[4] >= b[5])) return fail();
  if (p.successful_count !== p.fits.filter(f => f.status === "converged").length) return fail();
  const q = p.quantiles_successful_only;
  if (!p.successful_count) { if (q !== null) return fail(); }
  else {
    if (!q || [q.p05, q.p50, q.p95].some(a => !Array.isArray(a) ||
        a.length !== p.active_cell_bounds_m.length || !a.every(finite))) return fail();
    if (q.p05.some((v, i) => v > q.p50[i] || q.p50[i] > q.p95[i])) return fail();
  }
  return p;
}
