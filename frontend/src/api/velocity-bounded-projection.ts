/** Euclidean projection onto the slowness box intersected with A(s - base) = 0.
 * The row-space basis is built with pivoted, twice-reorthogonalized Gram–Schmidt.
 * The caller must independently check the original ray constraints after projection.
 */
export function projectVelocitySlowness(base: number[], learned: number[], rows: [number, number][][], alpha = 1) {
  const n = base.length, lower = 1 / 4000, upper = 1 / 1400, tolerance = 1e-12;
  if (!n || learned.length !== n || !Number.isFinite(alpha) || alpha < 0 || alpha > 2 ||
      base.some(v => !Number.isFinite(v) || v < 1400 - 1e-9 || v > 4000 + 1e-9) ||
      learned.some(v => !Number.isFinite(v) || v < 1400 || v > 4000)) throw new Error("Invalid projection inputs");
  const matrix = rows.map(pairs => {
    const row = new Float64Array(n);
    for (const [i, length] of pairs) {
      if (!Number.isInteger(i) || i < 0 || i >= n || !Number.isFinite(length) || length < 0) throw new Error("Invalid ray operator");
      row[i] += length;
    }
    return row;
  });
  const dot = (a: Float64Array, b: Float64Array) => { let s = 0; for (let i = 0; i < n; i++) s += a[i]*b[i]; return s; };
  const work = matrix.map(r => r.slice()), basis: Float64Array[] = [];
  const maxNorm = Math.sqrt(Math.max(0, ...work.map(r => dot(r,r))));
  const rankTolerance = Number.EPSILON * Math.max(rows.length, n) * maxNorm;
  for (let k = 0; k < Math.min(rows.length,n); k++) {
    let pivot = k, best = -1;
    for (let j = k; j < work.length; j++) { const norm = dot(work[j],work[j]); if (norm > best) { best = norm; pivot = j; } }
    if (Math.sqrt(Math.max(0,best)) <= rankTolerance) break;
    [work[k],work[pivot]] = [work[pivot],work[k]];
    const v = work[k].slice();
    for (let pass = 0; pass < 2; pass++) for (const u of basis) { const d = dot(v,u); for (let i = 0; i < n; i++) v[i] -= d*u[i]; }
    const norm = Math.sqrt(dot(v,v));
    if (norm <= rankTolerance) break;
    for (let i = 0; i < n; i++) v[i] /= norm;
    basis.push(v);
    for (let j = k+1; j < work.length; j++) {
      const d = dot(work[j],v); for (let i = 0; i < n; i++) work[j][i] -= d*v[i];
    }
  }
  const nullProject = (v: Float64Array) => {
    const out = v.slice();
    for (const u of basis) { const d = dot(v,u); for (let i = 0; i < n; i++) out[i] -= d*u[i]; }
    return out;
  };
  const b = Float64Array.from(base,v => 1/v), p = new Float64Array(n), q = new Float64Array(n);
  let x = Float64Array.from(learned,(v,i) => alpha*(1/v-b[i]));
  for (let iteration = 1; iteration <= 2000; iteration++) {
    const old = x, y = Float64Array.from(x,(v,i) => v+p[i]), z = nullProject(y);
    for (let i = 0; i < n; i++) p[i] = y[i]-z[i];
    x = Float64Array.from(z,(v,i) => Math.max(lower-b[i],Math.min(upper-b[i],v+q[i])));
    for (let i = 0; i < n; i++) q[i] = z[i]+q[i]-x[i];
    const projected = nullProject(x);
    let change = 0, error = 0;
    for (let i = 0; i < n; i++) { change = Math.max(change,Math.abs(x[i]-old[i])); error = Math.max(error,Math.abs(x[i]-projected[i])); }
    if (change <= tolerance && error <= tolerance) {
      const rayChange = Math.max(0,...matrix.map(row => Math.abs(dot(row,x))));
      const scale = Math.max(1,...matrix.map(row => row.reduce((s,v) => s+Math.abs(v),0)));
      if (rayChange > tolerance*scale) throw new Error("Projection failed original ray constraint");
      return { velocity: Array.from(x,(v,i) => Math.max(1400,Math.min(4000,1/(b[i]+v)))),
        diagnostics: { iterations: iteration, rank: basis.length, nullity: n-basis.length,
          subspace_error_s_per_m: error, max_ray_change_s: rayChange, alpha } };
    }
  }
  throw new Error("Box/nullspace projection did not converge");
}
