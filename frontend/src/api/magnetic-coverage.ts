import type { MagneticRow } from "./magnetic-result";

export type CoverageClass = "development" | "outer" | "excluded";
export type CoverageFilter = CoverageClass | "all";
export const coverageClass = (row: MagneticRow): CoverageClass => row.usable ? row.role : "excluded";
export const coverageRows = (rows: MagneticRow[], filter: CoverageFilter) =>
  filter === "all" ? rows : rows.filter(row => coverageClass(row) === filter);

/** Equal metric scale, including collinear and coincident acquisitions. */
export function coverageProjection(rows: MagneticRow[]) {
  if (!rows.length) return null;
  let xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity;
  for (const { xyz_m: [x, y] } of rows) {
    xmin = Math.min(xmin, x); xmax = Math.max(xmax, x);
    ymin = Math.min(ymin, y); ymax = Math.max(ymax, y);
  }
  const scale = Math.min(620 / Math.max(xmax - xmin, 1e-9), 250 / Math.max(ymax - ymin, 1e-9));
  const cx = xmin / 2 + xmax / 2, cy = ymin / 2 + ymax / 2;
  return { xmin, xmax, ymin, ymax, scale,
    x: (v: number) => 395 + (v - cx) * scale,
    y: (v: number) => 155 - (v - cy) * scale };
}
