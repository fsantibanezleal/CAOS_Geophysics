/** Inspect native M01 exports. File hashes establish consistency, not authorship. */
type RecordValue = Record<string, unknown>;
const object = (v: unknown): RecordValue => {
  if (!v || typeof v !== "object" || Array.isArray(v)) throw new Error("Expected a JSON object.");
  return v as RecordValue;
};
const vector = (v: unknown, n?: number): number[] => {
  if (!Array.isArray(v) || (n !== undefined && v.length !== n) || v.length > 12000 ||
      v.some(x => typeof x !== "number" || !Number.isFinite(x))) throw new Error("Invalid numeric vector.");
  return v as number[];
};
const nullable = (v: unknown, n: number): (number | null)[] => {
  if (!Array.isArray(v) || v.length !== n || v.some(x => x !== null && (typeof x !== "number" || !Number.isFinite(x))))
    throw new Error("Invalid masked grid.");
  return v as (number | null)[];
};
export type TransformView = {
  x: number[]; y: number[]; grids: {height: number; values: (number|null)[]; sigma: (number|null)[]}[];
  stations: {id: string; x: number; y: number; observed: number; predicted: number|null; residual: number|null; sigma: number; partition: string}[];
  holdout: RecordValue; selection: RecordValue; source: string; resultSha: string;
  sources: [number,number,number][]; coefficients: number[]; training: [number,number][]; radius: number; minimumHeight: number;
};
async function hash(bytes: ArrayBuffer) {
  return [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(v => v.toString(16).padStart(2,"0")).join("");
}
export async function readGravityTransform(resultFile: File, receiptFile: File): Promise<TransformView> {
  if (!resultFile.size || resultFile.size > 64*1024*1024 || !receiptFile.size || receiptFile.size > 1024*1024)
    throw new Error("Result must be at most 64 MiB and receipt at most 1 MiB.");
  const bytes = await resultFile.arrayBuffer(), receipt = object(JSON.parse(await receiptFile.text()));
  if (receipt.schema_version !== "gravity-transform-export-1" || !Array.isArray(receipt.files))
    throw new Error("Unsupported transform receipt.");
  const entry = receipt.files.map(object).find(f => f.name === "result.json");
  const resultSha = await hash(bytes);
  if (!entry || entry.bytes !== bytes.byteLength || entry.sha256 !== resultSha) throw new Error("Result file hash or size differs from receipt.");
  const result = object(JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(bytes)));
  if (result.schema_version !== "gravity-transform-result-1") throw new Error("Unsupported transform result.");
  const axes = object(result.axes), geometry = object(result.geometry), stations = object(result.stations);
  if (axes.grid_axis_order !== "northing,easting" || axes.unit !== "mGal" || geometry.coordinate_unit !== "m")
    throw new Error("Unsupported grid axes or units.");
  const x = vector(axes.easting_m), y = vector(axes.northing_m), size = x.length*y.length;
  if (x.length < 3 || y.length < 3 || size > 12000 || x.some((v,i) => i > 0 && v <= x[i-1]) || y.some((v,i) => i > 0 && v <= y[i-1]))
    throw new Error("Invalid grid dimensions or axis ordering.");
  for (const axis of [x,y]) {
    const step = axis[1]-axis[0];
    if (axis.some((v,i) => Math.abs((v-axis[0])-i*step) > Math.max(1e-7,Math.abs(i*step)*1e-10)))
      throw new Error("Grid axes must be uniformly spaced.");
  }
  if (!Array.isArray(result.grids) || !result.grids.length || result.grids.length > 8) throw new Error("Invalid grid count.");
  const grids = result.grids.map(item => {
    const g = object(item);
    if (!Array.isArray(g.shape) || g.shape[0] !== y.length || g.shape[1] !== x.length || typeof g.height_m !== "number" || !Number.isFinite(g.height_m) ||
        !Array.isArray(g.covered) || g.covered.length !== size || g.covered.some(v => typeof v !== "boolean")) throw new Error("Invalid grid geometry.");
    const values = nullable(g.predicted_mgal,size), sigma = nullable(g.conditional_sigma_mgal,size);
    const covered = g.covered as boolean[];
    if (values.some((v,i) => (v !== null) !== covered[i]) || sigma.some((v,i) => (v !== null) !== covered[i] || (v !== null && v < 0)))
      throw new Error("Grid coverage or uncertainty differs.");
    return {height:g.height_m, values, sigma};
  });
  const ids = stations.station_ids;
  if (!Array.isArray(ids) || !ids.length || ids.length > 400 || ids.some(v => typeof v !== "string") || new Set(ids).size !== ids.length)
    throw new Error("Invalid station identifiers.");
  const n = ids.length, sx = vector(geometry.easting_m,n), sy = vector(geometry.northing_m,n), observed = vector(stations.observed_mgal,n);
  const predicted = nullable(stations.predicted_mgal,n), partition = object(result.split).partition;
  const sigma = vector(stations.fit_sigma_mgal,n);
  if (sigma.some(v => v <= 0)) throw new Error("Invalid station fit uncertainty.");
  const residual = nullable(stations.signed_predicted_minus_observed_mgal,n);
  if (residual.some((v,i) => predicted[i] === null ? v !== null : v === null || Math.abs(v-(predicted[i]!-observed[i])) > 1e-8))
    throw new Error("Station residuals disagree with observed and predicted values.");
  if (!Array.isArray(partition) || partition.length !== n || partition.some(v => !["train","holdout","masked"].includes(v)))
    throw new Error("Invalid station split.");
  if (partition.some((v,i) => v === "masked" && predicted[i] !== null)) throw new Error("Masked stations cannot have published predictions.");
  const model = object(result.model), indices = model.training_indices, points = model.points_m;
  const receiverHeights = vector(geometry.upward_m,n);
  if (!Array.isArray(indices) || indices.length < 12 || indices.length > n || new Set(indices).size !== indices.length ||
      indices.some(i => !Number.isSafeInteger(i) || i < 0 || i >= n || partition[i] !== "train") ||
      !Array.isArray(points) || points.length !== 3) throw new Error("Invalid source model or training indices.");
  const xyz = points.map(p => vector(p,indices.length)), coefficients = vector(model.coefficients_mgal_m,indices.length);
  if (indices.some((index,i) => xyz[0][i] !== sx[index] || xyz[1][i] !== sy[index])) throw new Error("Model sources disagree with training geometry.");
  const radius = object(result.config).coverage_radius_m;
  if (typeof radius !== "number" || !Number.isFinite(radius) || radius <= 0 || radius > 20000) throw new Error("Invalid coverage radius.");
  return {x,y,grids,stations:ids.map((id,i) => ({id,x:sx[i],y:sy[i],observed:observed[i],predicted:predicted[i],residual:residual[i],sigma:sigma[i],partition:partition[i]})),
    holdout:object(object(result.evaluation).holdout), selection:object(result.selection),
    source:String(object(result.provenance).source_sha256), resultSha,
    sources:indices.map((_,i)=>[xyz[0][i],xyz[1][i],xyz[2][i]]), coefficients,
    training:indices.map(i=>[sx[i],sy[i]]), radius, minimumHeight:Math.max(...receiverHeights)};
}

/** Equivalent-source gravity interpolant at a point, with native support gates. */
export function evaluateGravityPoint(view: TransformView, x:number, y:number, height:number) {
  if (![x,y,height].every(Number.isFinite) || height <= Math.max(...view.sources.map(s=>s[2])))
    throw new Error("Point must be finite and above the source plane.");
  if (height < view.minimumHeight) throw new Error("Downward continuation is not supported.");
  const nearest = Math.min(...view.training.map(([a,b])=>Math.hypot(a-x,b-y)));
  if (nearest > view.radius) throw new Error("Point is outside the training coverage radius.");
  const cross = (a:[number,number],b:[number,number],c:[number,number]) => (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
  const sorted = [...view.training].sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
  const half = (points:[number,number][]) => {
    const out:[number,number][]=[];
    for (const p of points) {
      while (out.length >= 2 && cross(out[out.length-2],out[out.length-1],p) <= 0) out.pop();
      out.push(p);
    }
    return out;
  };
  const lower=half(sorted), upper=half([...sorted].reverse());
  const hull=[...lower.slice(0,-1),...upper.slice(0,-1)];
  if (hull.length < 3 || hull.some((p,i)=>cross(p,hull[(i+1)%hull.length],[x,y]) < -1e-8))
    throw new Error("Point is outside the training convex hull.");
  let value = 0;
  for (let i=0;i<view.sources.length;i++) {
    const [a,b,c]=view.sources[i], distance=Math.hypot(x-a,y-b,height-c);
    if (distance <= 0) throw new Error("Point intersects an equivalent source.");
    value += view.coefficients[i]/distance;
  }
  if (!Number.isFinite(value)) throw new Error("Nonfinite continuation result.");
  return {value,nearest};
}
