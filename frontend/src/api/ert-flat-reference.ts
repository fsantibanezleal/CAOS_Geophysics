/** Horizontal, homogeneous half-space reference. This does not correct topography. */
export type FlatErtRow = { row: number; midpoint_m: number | null; ab_span_m: number | null;
  factor_m: number | null; apparent_ohm_m: number | null; status: "computed" | "invalid-geometry" | "nonfinite" };

export function flatErtReference(sensors: number[][], abmn: number[][], resistance: number[]): FlatErtRow[] {
  if (abmn.length !== resistance.length || abmn.length > 20000 || sensors.length > 20000)
    throw new Error("ERT reference dimensions exceed the supported contract.");
  return abmn.map((ids, row) => {
    const invalid = (status: "invalid-geometry" | "nonfinite"): FlatErtRow => ({ row, midpoint_m: null, ab_span_m: null,
      factor_m: null, apparent_ohm_m: null, status });
    if (ids.length !== 4 || new Set(ids).size !== 4 || ids.some(i => !Number.isInteger(i) || i < 0 || i >= sensors.length))
      return invalid("invalid-geometry");
    const [a, b, m, n] = ids.map(i => sensors[i]?.[0]);
    if (![a, b, m, n, resistance[row]].every(Number.isFinite)) return invalid("nonfinite");
    const distances = [Math.abs(a-m), Math.abs(a-n), Math.abs(b-m), Math.abs(b-n)];
    if (distances.some(d => d === 0 || !Number.isFinite(d))) return invalid("invalid-geometry");
    const [am, an, bm, bn] = distances.map(d => 1 / d);
    const denominator = am - an - bm + bn;
    const scale = am + an + bm + bn;
    if (!Number.isFinite(denominator) || denominator <= 32 * Number.EPSILON * scale)
      return invalid("invalid-geometry");
    const factor = 2 * Math.PI / denominator, rho = factor * resistance[row];
    const midpoint = a / 2 + b / 2, span = Math.abs(b - a);
    if (![factor, rho, midpoint, span].every(Number.isFinite) || factor <= 0) return invalid("nonfinite");
    return { row, midpoint_m: midpoint, ab_span_m: span, factor_m: factor, apparent_ohm_m: rho, status: "computed" };
  });
}

export function flatErtReceipt(rows: FlatErtRow[]) {
  return { schema: "geophysics.ert-flat-reference/v1", basis: "horizontal-halfspace-signed-abmn",
    formula: "k=2*pi/(1/rAM-1/rAN-1/rBM+1/rBN); rho_a=k*R; horizontal distances",
    topography_used: false, inversion_performed: false, rows };
}
