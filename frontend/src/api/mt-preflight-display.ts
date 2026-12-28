export type Tensor = { real: number[][][]; imag: number[][][]; sigma: number[][][]; rotation_deg: number[] };
export type Preview = { id: string; frequencies_hz: number[]; tensor: Tensor; provenance: Record<string, unknown> };
export type Scores = { xx_component_wrms: number; yy_component_wrms: number; antisymmetry_conservative_wrms: number; threshold: number; passes_screen: boolean };
export const MIN_BYTES = 128;
export const MAX_BYTES = 5 * 1024 * 1024;
const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export function checkedPreview(value: unknown, hash: string, bytes: number): { preview: Preview; scores: Scores } {
  if (!record(value) || !record(value.tensor) || !record(value.provenance) ||
      value.schema !== "caos/edi-preflight-preview/v1" || value.one_d_inversion_eligible !== false ||
      value.provenance.official_parser_verified !== false || !record(value.compatibility) ||
      value.provenance.source_sha256 !== hash || value.provenance.source_bytes !== bytes ||
      !Array.isArray(value.frequencies_hz) || value.frequencies_hz.length < 2 || value.frequencies_hz.length > 512)
    throw new Error("EDI preview identity or dimensions are invalid.");
  const f = value.frequencies_hz;
  if (!f.every((v, i) => finite(v) && v > 0 && (i === 0 || v > f[i - 1]))) throw new Error("Invalid frequency axis.");
  for (const key of ["real", "imag", "sigma"] as const) {
    const a = value.tensor[key];
    if (!Array.isArray(a) || a.length !== f.length || !a.every(m => Array.isArray(m) && m.length === 2 &&
        m.every(row => Array.isArray(row) && row.length === 2 && row.every(v => finite(v) && (key !== "sigma" || v > 0)))))
      throw new Error("Invalid impedance tensor or uncertainty.");
  }
  const rotation = value.tensor.rotation_deg;
  if (!Array.isArray(rotation) || rotation.length !== f.length || !rotation.every(finite)) throw new Error("Invalid rotation axis.");
  const preview: Preview = { ...value, id: typeof value.id === "string" ? value.id : "", frequencies_hz: f as number[],
    tensor: value.tensor as Tensor, provenance: value.provenance };
  const c = value.compatibility;
  const keys = ["xx_component_wrms", "yy_component_wrms", "antisymmetry_conservative_wrms"] as const;
  const local = screenScores(preview.tensor);
  if (c.threshold !== 3 || typeof c.passes_screen !== "boolean" || c.passes_screen !== local.passes_screen ||
      !keys.every(key => finite(c[key]) && c[key] >= 0 && Math.abs(c[key] - local[key]) <= 1e-10 * Math.max(1, c[key], local[key])))
    throw new Error("Browser scores disagree with canonical EDI compatibility.");
  return { preview, scores: c as Scores };
}

function screenScores(t: Tensor): Scores {
  const n = t.real.length;
  const score = (a: number, b: number, anti = false) => Math.sqrt(t.real.reduce((sum, row, i) => {
    const re = anti ? row[0][1] + row[1][0] : row[a][b];
    const im = anti ? t.imag[i][0][1] + t.imag[i][1][0] : t.imag[i][a][b];
    const sd = anti ? t.sigma[i][0][1] + t.sigma[i][1][0] : t.sigma[i][a][b];
    return sum + (re * re + im * im) / (sd * sd);
  }, 0) / (2 * n));
  const xx = score(0, 0), yy = score(1, 1), anti = score(0, 1, true);
  if (![xx, yy, anti].every(Number.isFinite)) throw new Error("Nonfinite tensor screening score.");
  return { xx_component_wrms: xx, yy_component_wrms: yy, antisymmetry_conservative_wrms: anti,
    threshold: 3, passes_screen: [xx, yy, anti].every(v => v <= 3) };
}
