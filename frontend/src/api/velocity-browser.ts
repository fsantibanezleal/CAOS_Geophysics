import { strictVelocityJson } from "./velocity-local-contracts";
import { projectVelocitySlowness } from "./velocity-bounded-projection";

const GRID = 16, DX = 50, EXTENT = GRID * DX, CELLS = GRID * GRID;
export type VelocityRequest = {
  schema: "geophysics.velocity-user-data/v1"; id: string;
  source: { citation: string; rights: "owner-permitted" | "CC0" | "CC-BY"; scope: "owner-provided" | "synthetic-control" };
  frame: "local-x-z-down"; units: { distance: "m"; time: "s"; velocity: "m/s" };
  ray_ids: string[]; rays_m: number[][]; times_s: number[]; sigma_s: number[]; lambda: number;
};
export type BrowserVelocityResult = {
  schema: "geophysics.velocity-browser-result/v2"; method: "fixed-straight-ray weighted slowness inversion";
  request: VelocityRequest; velocity_m_s: number[][]; predicted_s: number[]; residual_s: number[];
  normalized_residual: number[]; bilinear_predicted_s: number[]; coverage_m: number[][];
  metrics: { data_wrms: number; data_chi_square: number; cell_vs_bilinear_rmse_s: number; active_bound_cells: number;
    regularizer: number; kkt_inf_norm: number; kkt_relative: number; kkt_relative_tolerance: number; solver_iterations: number };
  solver: "Deterministic primal active-set box-QP with projected KKT gate";
  learned?: {
    method: "M12 physics-v2 residual CNN" | "M12 residual-v3.1 CNN"; status: "exploratory-unvalidated";
    checkpoint_sha256: string; onnx_sha256: string; velocity_m_s: number[][];
    predicted_s: number[]; residual_s: number[]; normalized_residual: number[];
    bilinear_predicted_s: number[];
    supported_cells: boolean[][]; supported_cell_fraction: number;
    metrics: { data_wrms: number; data_chi_square: number; unsupported_cells: number };
    limitations: string[];
  };
  projected?: {
    method: "Box-feasible null-space projection of browser CNN correction";
    velocity_m_s: number[][]; predicted_s: number[]; residual_s: number[]; normalized_residual: number[];
    bilinear_predicted_s: number[];
    metrics: { data_wrms: number; data_chi_square: number };
    diagnostics: ReturnType<typeof projectVelocitySlowness>["diagnostics"];
  };
  residual_v31_baseline?: {
    method: "M12 v3.1 fixed-lambda clipped slowness comparator";
    lambda: 100; assumed_sigma_s: 0.01; velocity_m_s: number[][];
    predicted_s: number[]; residual_s: number[]; normalized_residual: number[];
    bilinear_predicted_s: number[];
    metrics: { data_wrms: number; data_chi_square: number };
  };
  residual_v31?: NonNullable<BrowserVelocityResult["learned"]>;
  residual_v31_projected?: NonNullable<BrowserVelocityResult["projected"]>;
  point_spread?: {
    method: "Fixed-active-set linearized slowness resolution column";
    target_cell: number; response: number[][]; diagonal: number;
    free_cells: number; active_cells: number; units: "1";
    target_conditional_noise_std_m_s: number; target_on_bound: boolean;
  };
  tradeoff?: ReturnType<typeof import("./velocity-tradeoff").velocityTradeoff>;
  execution: { location: "browser"; uploaded: false; field_truth_known: false; field_validated: false; heldout_advantage: false };
};

export function velocityRequestWithLambda(bytes: Uint8Array, lambda: number): Uint8Array {
  const request = parseVelocityRequest(bytes);
  const selected = finite(lambda, 1e-6, 1e6, true);
  return new TextEncoder().encode(JSON.stringify({ ...request, lambda: selected }));
}

const fail = (): never => { throw new Error("First-arrival request rejected: invalid schema, units, values or geometry"); };
const finite = (x: unknown, lo: number, hi: number, openLo = false): number => {
  if (typeof x !== "number" || !Number.isFinite(x) || (openLo ? x <= lo : x < lo) || x > hi) return fail();
  return x;
};

/** Strictly admit a user-supplied request before building any numerical arrays. */
export function parseVelocityRequest(bytes: Uint8Array): VelocityRequest {
  const d = strictVelocityJson(bytes, 400000, 512 * 1024, 12) as Record<string, unknown>;
  const exact = (v: unknown, keys: string[]) => {
    if (!v || typeof v !== "object" || Array.isArray(v) || Object.keys(v).length !== keys.length || !keys.every(k => Object.hasOwn(v, k))) return fail();
    return v as Record<string, unknown>;
  };
  const q = exact(d, ["schema", "id", "source", "frame", "units", "ray_ids", "rays_m", "times_s", "sigma_s", "lambda"]);
  if (q.schema !== "geophysics.velocity-user-data/v1" || typeof q.id !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(q.id)) return fail();
  const source = exact(q.source, ["citation", "rights", "scope"]);
  if (typeof source.citation !== "string" || !source.citation.trim() || source.citation.length > 2048 ||
      !["owner-permitted", "CC0", "CC-BY"].includes(String(source.rights)) ||
      !["owner-provided", "synthetic-control"].includes(String(source.scope))) return fail();
  if (q.frame !== "local-x-z-down") return fail();
  const units = exact(q.units, ["distance", "time", "velocity"]);
  if (units.distance !== "m" || units.time !== "s" || units.velocity !== "m/s") return fail();
  if (!Array.isArray(q.ray_ids) || !Array.isArray(q.rays_m) || !Array.isArray(q.times_s) || !Array.isArray(q.sigma_s)) return fail();
  const n = q.ray_ids.length;
  if (n < 8 || n > 2048 || q.rays_m.length !== n || q.times_s.length !== n || q.sigma_s.length !== n) return fail();
  const ids = new Set<string>();
  q.ray_ids.forEach(id => { if (typeof id !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(id) || ids.has(id)) return fail(); ids.add(id); });
  const rays = q.rays_m.map(ray => {
    if (!Array.isArray(ray) || ray.length !== 4) return fail();
    const [x0,z0,x1,z1] = ray.map(v => finite(v, 0, EXTENT));
    if (Math.hypot(x1-x0,z1-z0) < 0.001) return fail();
    return [x0,z0,x1,z1];
  });
  const times = q.times_s.map(v => finite(v, 0, 100, true));
  const sigma = q.sigma_s.map(v => finite(v, 0, 10, true));
  const lambda = finite(q.lambda, 1e-6, 1e6, true);
  return { schema: "geophysics.velocity-user-data/v1", id: q.id,
    source: { citation: source.citation, rights: source.rights as VelocityRequest["source"]["rights"], scope: source.scope as VelocityRequest["source"]["scope"] },
    frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" }, ray_ids: [...q.ray_ids], rays_m: rays, times_s: times, sigma_s: sigma, lambda };
}

export type VelocityCsvMapping = { id: string; sourceX: string; sourceZ: string; receiverX: string; receiverZ: string; time: string; sigma: string };
export type VelocityCsvSource = VelocityRequest["source"];

function parseCsvRecords(text: string): string[][] {
  const rows: string[][] = [], row: string[] = [];
  let field = "", quoted = false, closed = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"') {
        if (text[i + 1] === '"') { field += '"'; i++; }
        else { quoted = false; closed = true; }
      } else if (ch === "\r" || ch === "\n") return fail();
      else field += ch;
      continue;
    }
    if (closed && ch !== "," && ch !== "\r" && ch !== "\n") return fail();
    if (ch === '"') {
      if (field.length !== 0 || closed) return fail();
      quoted = true;
    } else if (ch === ",") {
      row.push(field.trim()); field = ""; closed = false;
    } else if (ch === "\r" || ch === "\n") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(field.trim());
      if (row.some(value => value.length) || rows.length) rows.push([...row]);
      row.length = 0; field = ""; closed = false;
    } else field += ch;
    if (field.length > 2048 || row.length > 64 || rows.length > 2048) return fail();
  }
  if (quoted) return fail();
  row.push(field.trim());
  if (row.some(value => value.length)) rows.push([...row]);
  if (rows.length < 9 || rows.length > 2049) return fail();
  return rows;
}

export function velocityCsvHeaders(bytes: Uint8Array): string[] {
  if (!(bytes instanceof Uint8Array) || bytes.byteLength < 1 || bytes.byteLength > 512 * 1024) return fail();
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    if (text.charCodeAt(0) === 0xfeff || /\u0000/.test(text)) return fail();
    const headers = parseCsvRecords(text)[0];
    if (headers.length < 7 || headers.length > 64 || headers.some(value => !value || value.length > 128) || new Set(headers).size !== headers.length) return fail();
    return headers;
  } catch { return fail(); }
}

/** Build the closed local M09 request from explicitly mapped CSV columns; no column or unit guessing. */
export function parseVelocityCsv(bytes: Uint8Array, options: {
  id: string; citation: string; rights: VelocityCsvSource["rights"]; scope: VelocityCsvSource["scope"];
  lambda: number; mapping: VelocityCsvMapping;
}): VelocityRequest {
  if (!(bytes instanceof Uint8Array) || bytes.byteLength < 1 || bytes.byteLength > 512 * 1024) return fail();
  let text: string;
  try { text = new TextDecoder("utf-8", { fatal: true }).decode(bytes); } catch { return fail(); }
  if (text.charCodeAt(0) === 0xfeff || /\u0000/.test(text)) return fail();
  const rows = parseCsvRecords(text), headers = rows[0];
  if (headers.length < 7 || headers.length > 64 || headers.some(value => !value || value.length > 128) || new Set(headers).size !== headers.length) return fail();
  const mapped = Object.values(options.mapping);
  if (mapped.length !== 7 || mapped.some(value => !headers.includes(value)) || new Set(mapped).size !== 7) return fail();
  const index = Object.fromEntries(headers.map((name, i) => [name, i]));
  const col = (name: string) => index[name];
  const request: VelocityRequest = {
    schema: "geophysics.velocity-user-data/v1", id: options.id,
    source: { citation: options.citation, rights: options.rights, scope: options.scope },
    frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" },
    ray_ids: [], rays_m: [], times_s: [], sigma_s: [], lambda: finite(options.lambda, 1e-6, 1e6, true),
  };
  for (const row of rows.slice(1)) {
    if (row.length !== headers.length) return fail();
    const at = (name: string) => row[col(name)];
    const number = (name: string) => {
      const value = at(name);
      if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value)) return fail();
      const parsed = Number(value);
      if (!Number.isFinite(parsed)) return fail();
      return parsed;
    };
    request.ray_ids.push(at(options.mapping.id));
    request.rays_m.push([number(options.mapping.sourceX), number(options.mapping.sourceZ), number(options.mapping.receiverX), number(options.mapping.receiverZ)]);
    request.times_s.push(number(options.mapping.time)); request.sigma_s.push(number(options.mapping.sigma));
  }
  return parseVelocityRequest(new TextEncoder().encode(JSON.stringify(request)));
}

function crossingRow(ray: number[]): { pairs: [number, number][]; length: number } {
  const [x0,z0,x1,z1] = ray, dx=x1-x0, dz=z1-z0, edges=Array.from({length:GRID-1},(_,i)=>(i+1)*DX), ts=[0,1];
  if (dx !== 0) for (const edge of edges) ts.push((edge-x0)/dx);
  if (dz !== 0) for (const edge of edges) ts.push((edge-z0)/dz);
  const sorted=[...new Set(ts.filter(t=>t>=0&&t<=1))].sort((a,b)=>a-b), length=Math.hypot(dx,dz), acc=new Map<number,number>();
  for (let k=0;k<sorted.length-1;k++) {
    const dt=sorted[k+1]-sorted[k], mid=(sorted[k+1]+sorted[k])/2;
    const x=Math.max(0,Math.min(GRID-1,Math.floor((x0+mid*dx)/DX))), z=Math.max(0,Math.min(GRID-1,Math.floor((z0+mid*dz)/DX))), cell=z*GRID+x;
    acc.set(cell,(acc.get(cell)??0)+dt*length);
  }
  return {pairs:[...acc.entries()],length};
}

function choleskySolve(matrix: Float64Array[], rhs: Float64Array): Float64Array {
  const n=rhs.length, l=Array.from({length:n},()=>new Float64Array(n));
  for(let i=0;i<n;i++) for(let j=0;j<=i;j++) {
    let s=matrix[i][j]; for(let k=0;k<j;k++) s-=l[i][k]*l[j][k];
    if(i===j) { if(!(s>0) || !Number.isFinite(s)) throw new Error("Numerical solve failed: positive-definite system check"); l[i][j]=Math.sqrt(s); }
    else l[i][j]=s/l[j][j];
  }
  const y=new Float64Array(n), x=new Float64Array(n);
  for(let i=0;i<n;i++){let s=rhs[i];for(let j=0;j<i;j++)s-=l[i][j]*y[j];y[i]=s/l[i][i];}
  for(let i=n-1;i>=0;i--){let s=y[i];for(let j=i+1;j<n;j++)s-=l[j][i]*x[j];x[i]=s/l[i][i];}
  return x;
}

const KKT_RELATIVE_TOLERANCE = 1e-9, MAX_ACTIVE_SET_ITERATIONS = 512;
function solveBoxQuadratic(hessian: Float64Array[], rhs: Float64Array, lower: Float64Array, upper: Float64Array) {
  const n=rhs.length, value=new Float64Array(n), active=new Int8Array(n);
  for(let i=0;i<n;i++) { value[i]=Math.max(lower[i],Math.min(upper[i],0)); if(value[i]===lower[i])active[i]=-1; if(value[i]===upper[i])active[i]=1; }
  const gradientAt=(x:Float64Array)=>Float64Array.from({length:n},(_,i)=>hessian[i].reduce((s,v,j)=>s+v*x[j],0)-rhs[i]);
  const scaleAt=(x:Float64Array)=>{const g=gradientAt(x);return Math.max(1,...Array.from(rhs,Math.abs),...Array.from(g,(v,i)=>Math.abs(v+rhs[i])));};
  for(let iteration=1;iteration<=MAX_ACTIVE_SET_ITERATIONS;iteration++) {
    const free:number[]=[]; for(let i=0;i<n;i++)if(active[i]===0)free.push(i);
    const gradient=gradientAt(value), step=new Float64Array(n);
    if(free.length) {
      const face=free.map(i=>Float64Array.from(free,j=>hessian[i][j]));
      const faceStep=choleskySolve(face,Float64Array.from(free,i=>-gradient[i]));
      free.forEach((i,j)=>step[i]=faceStep[j]);
      let alpha=1; const blockers:{index:number;side:-1|1}[]=[];
      for(const i of free) {
        const direction=step[i]; if(direction===0)continue;
        const side=direction>0?1:-1, candidate=direction>0?(upper[i]-value[i])/direction:(lower[i]-value[i])/direction;
        if(candidate<alpha){alpha=Math.max(0,candidate);blockers.length=0;blockers.push({index:i,side});}
        else if(candidate===alpha)blockers.push({index:i,side});
      }
      for(let i=0;i<n;i++)value[i]+=alpha*step[i];
      if(alpha<1) {
        if(!blockers.length)throw new Error("Bounded inversion failed: blocking constraint was not identified");
        for(const {index,side} of blockers){value[index]=side<0?lower[index]:upper[index];active[index]=side;}
        continue;
      }
    }
    const gradientNow=gradientAt(value), scale=scaleAt(value), violations=new Float64Array(n);
    for(let i=0;i<n;i++)if(active[i]===-1)violations[i]=Math.max(-gradientNow[i],0);else if(active[i]===1)violations[i]=Math.max(gradientNow[i],0);
    const projected=Float64Array.from({length:n},(_,i)=>value[i]<=lower[i]?Math.min(gradientNow[i],0):value[i]>=upper[i]?Math.max(gradientNow[i],0):gradientNow[i]);
    const kktInf=Math.max(...Array.from(projected,Math.abs)), kktRelative=kktInf/scale;
    if(kktRelative<=KKT_RELATIVE_TOLERANCE) return {value,iterations:iteration,kktInf,kktRelative};
    let release=-1, largest=KKT_RELATIVE_TOLERANCE*scale;
    for(let i=0;i<n;i++)if(violations[i]>largest){largest=violations[i];release=i;}
    if(release>=0){active[release]=0;continue;}
    throw new Error("Bounded inversion failed: projected KKT residual exceeds tolerance");
  }
  throw new Error("Bounded inversion failed: active-set iteration limit reached");
}

function bilinearRow(ray: number[]): Float64Array {
  const [x0,z0,x1,z1]=ray, distance=Math.hypot(x1-x0,z1-z0), n=Math.ceil(distance/DX*8), row=new Float64Array(CELLS), step=distance/n;
  for(let i=0;i<n;i++){
    const f=(i+0.5)/n, gx=Math.max(0,Math.min(GRID-1,(x0+f*(x1-x0))/DX-0.5)), gz=Math.max(0,Math.min(GRID-1,(z0+f*(z1-z0))/DX-0.5));
    const ix=Math.floor(gx), iz=Math.floor(gz), jx=Math.min(ix+1,GRID-1), jz=Math.min(iz+1,GRID-1), ax=gx-ix, az=gz-iz;
    row[iz*GRID+ix]+=step*(1-ax)*(1-az); row[iz*GRID+jx]+=step*ax*(1-az); row[jz*GRID+ix]+=step*(1-ax)*az; row[jz*GRID+jx]+=step*ax*az;
  }
  return row;
}

/** Client-only port of the product's fixed straight-ray weighted slowness solve. */
export function calculateVelocityInBrowser(request: VelocityRequest, targetCell?: number): BrowserVelocityResult {
  if (targetCell !== undefined && (!Number.isInteger(targetCell) || targetCell < 0 || targetCell >= CELLS))
    throw new Error("Resolution target must be a cell index from 0 to 255");
  const n=request.ray_ids.length, rows=request.rays_m.map(crossingRow), qrows=request.rays_m.map(bilinearRow);
  const reference=Float64Array.from({length:CELLS},(_,i)=>2000+0.35*((Math.floor(i/GRID)+0.5)*DX));
  const s0=Float64Array.from(reference,v=>1/v), normal=Array.from({length:CELLS},(_,i)=>{const r=new Float64Array(CELLS);r[i]=0.01;return r;}), rhs=new Float64Array(CELLS), coverage=new Float64Array(CELLS);
  for(let r=0;r<n;r++){
    const {pairs}=rows[r], weight=1/(1000*request.sigma_s[r]), predicted0=pairs.reduce((sum,[j,len])=>sum+len*s0[j],0), y=(request.times_s[r]-predicted0)/request.sigma_s[r];
    for(const [i,len] of pairs){ const bi=len*weight; rhs[i]+=bi*y; coverage[i]+=len; for(const [j,lenj] of pairs) normal[i][j]+=bi*lenj*weight; }
  }
  for(let z=0;z<GRID;z++)for(let x=0;x<GRID;x++){
    const i=z*GRID+x;
    for(const j of [...(x<GRID-1?[i+1]:[]),...(z<GRID-1?[i+GRID]:[])]){normal[i][i]+=request.lambda;normal[j][j]+=request.lambda;normal[i][j]-=request.lambda;normal[j][i]-=request.lambda;}
  }
  const lower=Float64Array.from(s0,v=>1000*(1/4000-v)), upper=Float64Array.from(s0,v=>1000*(1/1400-v));
  const solved=solveBoxQuadratic(normal,rhs,lower,upper), q=solved.value;
  const velocity=Array.from({length:CELLS},(_,i)=>1/(s0[i]+q[i]/1000));
  const exportedQ=Float64Array.from(velocity,(v,i)=>1000*(1/v-s0[i]));
  const exportedGradient=Float64Array.from({length:CELLS},(_,i)=>normal[i].reduce((sum,v,j)=>sum+v*exportedQ[j],0)-rhs[i]);
  const scale=Math.max(1,...Array.from(rhs,Math.abs),...Array.from(exportedGradient,(v,i)=>Math.abs(v+rhs[i])));
  const projected=Float64Array.from(exportedGradient,(v,i)=>exportedQ[i]<=lower[i]?Math.min(v,0):exportedQ[i]>=upper[i]?Math.max(v,0):v);
  const exportedKktInf=Math.max(...Array.from(projected,Math.abs)), exportedKktRelative=exportedKktInf/scale;
  if(exportedKktRelative>KKT_RELATIVE_TOLERANCE||velocity.some(v=>v<1400||v>4000))throw new Error("Bounded inversion failed: exported model does not meet its physical KKT gate");
  let activeBoundCells=0,regularizer=0;
  for(let z=0;z<GRID;z++)for(let x=0;x<GRID;x++){
    const i=z*GRID+x;
    if(Math.abs(exportedQ[i]-lower[i])<=1e-10||Math.abs(exportedQ[i]-upper[i])<=1e-10)activeBoundCells++;
    regularizer+=0.01*exportedQ[i]*exportedQ[i];
    for(const j of [...(x<GRID-1?[i+1]:[]),...(z<GRID-1?[i+GRID]:[])])regularizer+=request.lambda*(exportedQ[i]-exportedQ[j])**2;
  }
  const predicted=rows.map(({pairs})=>pairs.reduce((sum,[j,len])=>sum+len/velocity[j],0));
  const alternate=qrows.map(row=>row.reduce((sum,len,j)=>sum+len/velocity[j],0));
  const residual=predicted.map((v,i)=>request.times_s[i]-v), normalized=residual.map((v,i)=>v/request.sigma_s[i]);
  const chi=normalized.reduce((s,v)=>s+v*v,0), diff=predicted.reduce((s,v,i)=>s+(v-alternate[i])**2,0);
  const result: BrowserVelocityResult = {schema:"geophysics.velocity-browser-result/v2",method:"fixed-straight-ray weighted slowness inversion",solver:"Deterministic primal active-set box-QP with projected KKT gate",request,
    velocity_m_s:Array.from({length:GRID},(_,z)=>velocity.slice(z*GRID,(z+1)*GRID)),predicted_s:predicted,residual_s:residual,normalized_residual:normalized,
    bilinear_predicted_s:alternate,coverage_m:Array.from({length:GRID},(_,z)=>Array.from(coverage.slice(z*GRID,(z+1)*GRID))),
    metrics:{data_wrms:Math.sqrt(chi/n),data_chi_square:chi,cell_vs_bilinear_rmse_s:Math.sqrt(diff/n),active_bound_cells:activeBoundCells,
      regularizer,kkt_inf_norm:exportedKktInf,kkt_relative:exportedKktRelative,kkt_relative_tolerance:KKT_RELATIVE_TOLERANCE,solver_iterations:solved.iterations},
    execution:{location:"browser",uploaded:false,field_truth_known:false,field_validated:false,heldout_advantage:false}};
  if (targetCell !== undefined) {
    // R_fj = H_ff^-1 G_fj, with H = G + regularization and fixed active bounds.
    // A unit perturbation of true scaled slowness in cell j is propagated
    // through the same data operator and the linearized free-face inverse.
    const free = Array.from({ length: CELLS }, (_, i) => i).filter(i =>
      exportedQ[i] > lower[i] + 1e-10 && exportedQ[i] < upper[i] - 1e-10);
    const column = new Float64Array(CELLS);
    for (let r = 0; r < n; r++) {
      const pairs = rows[r].pairs, targetLength = pairs.find(([i]) => i === targetCell)?.[1] ?? 0;
      const weightSquared = 1 / (1000 * request.sigma_s[r]) ** 2;
      for (const [i, len] of pairs) column[i] += len * targetLength * weightSquared;
    }
    const face = free.map(i => Float64Array.from(free, j => normal[i][j]));
    const values = choleskySolve(face, Float64Array.from(free, i => column[i]));
    const response = new Float64Array(CELLS);
    free.forEach((i, j) => { response[i] = values[j]; });
    // Propagate independent declared time errors through the same fixed-face
    // inverse. This is sampling variance of the linear estimator, not a prior
    // or posterior uncertainty estimate. Active targets have zero derivative.
    const targetFreeIndex = free.indexOf(targetCell);
    let noiseVariance = 0;
    if (targetFreeIndex >= 0) {
      const dual = choleskySolve(face, Float64Array.from(free, (_, i) => i === targetFreeIndex ? 1 : 0));
      const fullDual = new Float64Array(CELLS);
      free.forEach((i, j) => { fullDual[i] = dual[j]; });
      for (let r = 0; r < n; r++) {
        const sensitivity = rows[r].pairs.reduce((sum, [i, len]) => sum + len * fullDual[i], 0) / (1000 * request.sigma_s[r]);
        noiseVariance += sensitivity * sensitivity;
      }
    }
    result.point_spread = { method: "Fixed-active-set linearized slowness resolution column", target_cell: targetCell,
      response: Array.from({ length: GRID }, (_, z) => Array.from(response.slice(z * GRID, (z + 1) * GRID))),
      diagonal: response[targetCell], free_cells: free.length, active_cells: CELLS - free.length, units: "1",
      target_conditional_noise_std_m_s: velocity[targetCell] ** 2 / 1000 * Math.sqrt(noiseVariance),
      target_on_bound: targetFreeIndex < 0 };
  }
  return result;
}

/** Build the exact dimensionless/physical input channels used by physics-v2. */
export function velocityPhysicsFeatures(request: VelocityRequest): {
  tensor: Float32Array; coverage: number[][]; rows: ReturnType<typeof crossingRow>[];
} {
  const rows = request.rays_m.map(crossingRow);
  const reference = Float64Array.from({ length: CELLS }, (_, i) =>
    2000 + 0.35 * ((Math.floor(i / GRID) + 0.5) * DX));
  const coverage = new Float64Array(CELLS);
  const residualSlowness = new Float64Array(rows.length);
  for (let r = 0; r < rows.length; r++) {
    const length = rows[r].length;
    let backgroundTime = 0;
    for (const [cell, pathLength] of rows[r].pairs) {
      coverage[cell] += pathLength;
      backgroundTime += pathLength / reference[cell];
    }
    residualSlowness[r] = (request.times_s[r] - backgroundTime) / length;
  }
  const feature = new Float32Array(2 * CELLS);
  const maximumCoverage = Math.max(...coverage);
  if (!(maximumCoverage > 0) || !Number.isFinite(maximumCoverage))
    throw new Error("M12 feature coverage is empty or nonfinite");
  const accumulated = new Float64Array(CELLS);
  for (let r = 0; r < rows.length; r++) {
    for (const [cell, pathLength] of rows[r].pairs)
      accumulated[cell] += pathLength * residualSlowness[r];
  }
  for (let cell = 0; cell < CELLS; cell++) {
    feature[cell] = coverage[cell] > 0
      ? -accumulated[cell] / coverage[cell] * reference[cell] ** 2 / 400
      : 0;
    feature[CELLS + cell] = coverage[cell] / maximumCoverage;
  }
  return {
    tensor: feature,
    coverage: Array.from({ length: GRID }, (_, z) => Array.from(coverage.slice(z * GRID, (z + 1) * GRID))),
    rows,
  };
}

/** Reproduce the v3.1 study comparator, including its fixed noise scale and
 * post-solve clipping. This is deliberately separate from the bounded,
 * uncertainty-weighted classical solver used for the submitted survey. */
export function velocityResidualV31Baseline(request: VelocityRequest): NonNullable<BrowserVelocityResult["residual_v31_baseline"]> {
  const rows = request.rays_m.map(crossingRow);
  const reference = Float64Array.from({ length: CELLS }, (_, i) => 2000 + 0.35 * ((Math.floor(i / GRID) + 0.5) * DX));
  const s0 = Float64Array.from(reference, v => 1 / v);
  const normal = Array.from({ length: CELLS }, (_, i) => { const row = new Float64Array(CELLS); row[i] = 0.01; return row; });
  const rhs = new Float64Array(CELLS);
  for (let r = 0; r < rows.length; r++) {
    const { pairs } = rows[r];
    const residual = (request.times_s[r] - pairs.reduce((sum, [j, len]) => sum + len * s0[j], 0)) / 0.01;
    for (const [i, len] of pairs) {
      rhs[i] += (len / 10) * residual;
      for (const [j, other] of pairs) normal[i][j] += (len / 10) * (other / 10);
    }
  }
  for (let z = 0; z < GRID; z++) for (let x = 0; x < GRID; x++) {
    const i = z * GRID + x;
    for (const j of [...(x < GRID - 1 ? [i + 1] : []), ...(z < GRID - 1 ? [i + GRID] : [])]) {
      normal[i][i] += 100; normal[j][j] += 100; normal[i][j] -= 100; normal[j][i] -= 100;
    }
  }
  const q = choleskySolve(normal, rhs);
  const velocity = Array.from(q, (v, i) => 1 / Math.max(1 / 4000, Math.min(1 / 1400, s0[i] + v / 1000)));
  const predicted = rows.map(({ pairs }) => pairs.reduce((sum, [i, len]) => sum + len / velocity[i], 0));
  const residual = predicted.map((v, i) => request.times_s[i] - v);
  const normalized = residual.map((v, i) => v / request.sigma_s[i]);
  const chi = normalized.reduce((sum, v) => sum + v * v, 0);
  return { method: "M12 v3.1 fixed-lambda clipped slowness comparator", lambda: 100, assumed_sigma_s: 0.01,
    velocity_m_s: Array.from({ length: GRID }, (_, z) => velocity.slice(z * GRID, (z + 1) * GRID)),
    predicted_s: predicted, residual_s: residual, normalized_residual: normalized,
    bilinear_predicted_s: request.rays_m.map(ray => bilinearRow(ray).reduce((sum, len, i) => sum + len / velocity[i], 0)),
    metrics: { data_wrms: Math.sqrt(chi / rows.length), data_chi_square: chi } };
}

/** Run the separately pinned v3.1 residual network on its original three
 * channels. The projection uses the same comparator that supplied channel 0. */
export async function calculateM12ResidualV31InBrowser(
  result: BrowserVelocityResult, infer: (tensor: Float32Array) => Promise<Float32Array>,
  identities: { checkpointSha256: string; onnxSha256: string },
): Promise<void> {
  const baseline = velocityResidualV31Baseline(result.request);
  const { tensor: physical, coverage, rows } = velocityPhysicsFeatures(result.request);
  const features = new Float32Array(3 * CELLS), base = baseline.velocity_m_s.flat();
  for (let i = 0; i < CELLS; i++) {
    const reference = Math.fround(2000 + 0.35 * ((Math.floor(i / GRID) + 0.5) * DX));
    features[i] = Math.fround(Math.fround(Math.fround(base[i]) - reference) / 400);
  }
  features.set(physical, CELLS);
  const velocity = await infer(features);
  if (!(velocity instanceof Float32Array) || velocity.length !== CELLS ||
      [...velocity].some(v => !Number.isFinite(v) || v < 1400 || v > 4000))
    throw new Error("M12 v3.1 ONNX inference returned an invalid velocity grid");
  const predicted = rows.map(({ pairs }) => pairs.reduce((sum, [i, len]) => sum + len / velocity[i], 0));
  const residual = predicted.map((v, i) => result.request.times_s[i] - v);
  const normalized = residual.map((v, i) => v / result.request.sigma_s[i]);
  const chi = normalized.reduce((sum, v) => sum + v * v, 0);
  const supported = coverage.map(row => row.map(v => v > 0));
  const count = supported.flat().filter(Boolean).length;
  result.residual_v31_baseline = baseline;
  result.residual_v31 = { method: "M12 residual-v3.1 CNN", status: "exploratory-unvalidated",
    checkpoint_sha256: identities.checkpointSha256, onnx_sha256: identities.onnxSha256,
    velocity_m_s: Array.from({ length: GRID }, (_, z) => Array.from(velocity.slice(z * GRID, (z + 1) * GRID))),
    predicted_s: predicted, residual_s: residual, normalized_residual: normalized,
    bilinear_predicted_s: result.request.rays_m.map(ray => bilinearRow(ray).reduce((sum, len, i) => sum + len / velocity[i], 0)),
    supported_cells: supported, supported_cell_fraction: count / CELLS,
    metrics: { data_wrms: Math.sqrt(chi / rows.length), data_chi_square: chi, unsupported_cells: CELLS - count },
    limitations: ["Synthetic straight-ray training and evaluation only; no field accuracy established.",
      "The browser uses the fixed-lambda clipped comparator for v3.1, independently of the selected classical inversion lambda.",
      "Unsupported cells are prior-dominated. The synthetic study does not establish an advantage over clipping."] };
  result.residual_v31_projected = calculateBoundedProjection({ ...result,
    velocity_m_s: baseline.velocity_m_s, learned: result.residual_v31 });
}

/** Apply a caller-supplied ONNX session to one user survey without server transfer. */
export async function calculateM12PhysicsInBrowser(
  request: VelocityRequest,
  infer: (tensor: Float32Array) => Promise<Float32Array>,
  identities: { checkpointSha256: string; onnxSha256: string },
): Promise<NonNullable<BrowserVelocityResult["learned"]>> {
  const { tensor, coverage, rows } = velocityPhysicsFeatures(request);
  const velocity = await infer(tensor);
  if (!(velocity instanceof Float32Array) || velocity.length !== CELLS
      || [...velocity].some(value => !Number.isFinite(value) || value < 1400 || value > 4000))
    throw new Error("M12 ONNX inference returned an invalid velocity grid");
  const predicted = rows.map(({ pairs }) => pairs.reduce((sum, [cell, length]) => sum + length / velocity[cell], 0));
  const residual = predicted.map((value, i) => request.times_s[i] - value);
  const normalized = residual.map((value, i) => value / request.sigma_s[i]);
  const chi = normalized.reduce((sum, value) => sum + value * value, 0);
  const supported = coverage.map(row => row.map(value => value > 0));
  const supportedCount = supported.flat().filter(Boolean).length;
  return {
    method: "M12 physics-v2 residual CNN",
    status: "exploratory-unvalidated",
    checkpoint_sha256: identities.checkpointSha256,
    onnx_sha256: identities.onnxSha256,
    velocity_m_s: Array.from({ length: GRID }, (_, z) => Array.from(velocity.slice(z * GRID, (z + 1) * GRID))),
    predicted_s: predicted,
    bilinear_predicted_s: request.rays_m.map(ray => bilinearRow(ray).reduce((sum, length, cell) => sum + length / velocity[cell], 0)),
    residual_s: residual,
    normalized_residual: normalized,
    supported_cells: supported,
    supported_cell_fraction: supportedCount / CELLS,
    metrics: { data_wrms: Math.sqrt(chi / rows.length), data_chi_square: chi, unsupported_cells: CELLS - supportedCount },
    limitations: [
      "Synthetic training only; no field accuracy or generalization claim.",
      "The original held-out joint comparator failed; this output is exploratory.",
      "Fixed 16 by 16 grid, local 800 m domain and straight-ray input features.",
      "Unsupported cells are prior-dominated network output, not measured velocities.",
      "The normalized residual feature does not model pick uncertainty or correlated errors.",
    ],
  };
}

/** Project the pinned browser CNN correction while preserving classical ray predictions. */
export function calculateBoundedProjection(result: BrowserVelocityResult): NonNullable<BrowserVelocityResult["projected"]> {
  if (!result.learned) throw new Error("A verified CNN result is required for projection");
  const rows = result.request.rays_m.map(crossingRow);
  const { velocity, diagnostics } = projectVelocitySlowness(result.velocity_m_s.flat(), result.learned.velocity_m_s.flat(), rows.map(row => row.pairs));
  const predicted = rows.map(({ pairs }) => pairs.reduce((sum, [cell, length]) => sum + length / velocity[cell], 0));
  const residual = predicted.map((v, i) => result.request.times_s[i] - v);
  const normalized = residual.map((v, i) => v / result.request.sigma_s[i]);
  const chi = normalized.reduce((sum, v) => sum + v*v, 0);
  return { method: "Box-feasible null-space projection of browser CNN correction",
    velocity_m_s: Array.from({ length: GRID }, (_, z) => velocity.slice(z*GRID, (z+1)*GRID)),
    bilinear_predicted_s: result.request.rays_m.map(ray => bilinearRow(ray).reduce((sum, length, cell) => sum + length / velocity[cell], 0)),
    predicted_s: predicted, residual_s: residual, normalized_residual: normalized,
    metrics: { data_wrms: Math.sqrt(chi / residual.length), data_chi_square: chi }, diagnostics };
}

export function parseAndCalculateVelocity(bytes: Uint8Array, targetCell?: number) { const request=parseVelocityRequest(bytes); return calculateVelocityInBrowser(request, targetCell); }
