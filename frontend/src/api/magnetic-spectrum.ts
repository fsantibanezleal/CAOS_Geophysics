import type { MagneticRow } from "./magnetic-result";

export type ResidualSpectrum = { spacing: number; frequencies: number[]; power: number[] } | { reason: string };

/** One-sided Hann periodogram of one contiguous, uniformly spaced horizontal line. */
export function residualSpectrum(rows: MagneticRow[], group: string, component: number): ResidualSpectrum {
  const line = rows.filter(row => row.group_id === group);
  if (line.length < 4 || line.length > 2048) return { reason: "length" };
  if (line.some(row => !row.usable || !Number.isFinite(row.residual_nT?.[component]))) return { reason: "missing" };
  if (line.some((row, i) => i > 0 && row.row !== line[i - 1].row + 1)) return { reason: "spacing" };
  const dx = line[1].xyz_m[0] - line[0].xyz_m[0], dy = line[1].xyz_m[1] - line[0].xyz_m[1];
  const spacing = Math.hypot(dx, dy);
  if (!(spacing > 0)) return { reason: "spacing" };
  for (let i = 1; i < line.length; i++) {
    const x = line[i].xyz_m[0] - line[i - 1].xyz_m[0], y = line[i].xyz_m[1] - line[i - 1].xyz_m[1];
    if (Math.hypot(x - dx, y - dy) > Math.max(1e-6, spacing * 1e-6)) return { reason: "spacing" };
  }
  const n = line.length, values = line.map(row => row.residual_nT![component]);
  const mean = values.reduce((a, b) => a + b, 0) / n;
  const window = values.map((_, i) => .5 - .5 * Math.cos(2 * Math.PI * i / (n - 1)));
  const norm = window.reduce((a, b) => a + b * b, 0);
  const frequencies: number[] = [], power: number[] = [];
  for (let k = 0; k <= Math.floor(n / 2); k++) {
    let real = 0, imag = 0;
    for (let i = 0; i < n; i++) {
      const phase = 2 * Math.PI * k * i / n, value = (values[i] - mean) * window[i];
      real += value * Math.cos(phase); imag -= value * Math.sin(phase);
    }
    frequencies.push(k / (n * spacing));
    power.push((real * real + imag * imag) * spacing / norm * (k === 0 || (n % 2 === 0 && k === n / 2) ? 1 : 2));
  }
  return { spacing, frequencies, power };
}
