/** Bounded, client-side M01 land corrections. Heights must already be ellipsoidal. */
export type GravityTarget = "gravity_disturbance" | "bouguer_disturbance";
export type GravityOptions = { target: GravityTarget; density: number; densitySigma: number; uncertainty: "independent" | "conservative" };
export type GravityInput = { id: string; latitude: number; longitude: number; receiver: number; surface: number; gravity: number; gravitySigma: number; receiverSigma: number; surfaceSigma: number; latitudeSigma: number };
export type GravityRow = GravityInput & { normal: number; disturbance: number; plate: number; value: number; sigma: number; components: Record<string, number>; flagged: boolean };
export const PLATE = 2 * Math.PI * 6.67430e-11 * 1e5;
const A = 6378137, F = 1 / 298.257223563, B = A * (1 - F), E2 = A*A - B*B, E = Math.sqrt(E2), GM = 398600441800000, OMEGA = 7.292115e-5;
const Q0 = 0.5 * ((1 + 3 * (B/E)**2) * Math.atan2(E, B) - 3*B/E);

/** Closed-form WGS84 normal gravity, following Li and Götze (2001). Result in mGal. */
export function normalGravity(latitude: number, height: number): number {
  if (!Number.isFinite(latitude) || Math.abs(latitude) > 90 || !Number.isFinite(height) || height < 0 || height > 100000)
    throw new Error("Latitude or ellipsoidal height is outside the supported range.");
  const phi = latitude * Math.PI / 180, s = Math.sin(phi), c = Math.cos(phi);
  const beta = Math.atan2(B*s, A*c);
  let u = B, sinBeta2 = Math.sin(beta)**2;
  if (height !== 0) {
    const r2 = (A*Math.cos(beta) + height*c)**2, z2 = (B*Math.sin(beta) + height*s)**2;
    const r = (r2 + z2)/E2, d = (r2 - z2)/E2;
    const cp2 = 0.5 + r/2 - Math.sqrt(0.25 + r*r/4 - d/2);
    u = Math.sqrt(r2 + z2 - E2*cp2);
    sinBeta2 = 1 - cp2;
  }
  const qp = 3 * (1 + (u/E)**2) * (1 - u/E * Math.atan2(E, u)) - 1;
  const w = Math.sqrt((u*u + E2*sinBeta2)/(u*u + E2));
  return (GM/(u*u + E2) + (0.5*sinBeta2 - 1/6) * A*A*E*qp*OMEGA**2 / ((u*u + E2)*Q0) - (1-sinBeta2)*u*OMEGA**2) / w * 1e5;
}

const columns = ["station_id", "latitude_deg", "longitude_deg", "receiver_height_m", "surface_height_m", "gravity_mgal", "gravity_sigma_mgal", "receiver_sigma_m", "surface_sigma_m", "latitude_sigma_deg"];

/** RFC 4180 quoted fields, including embedded commas and escaped quotes. */
function records(text: string): string[][] {
  const rows: string[][] = []; let row: string[] = [], cell = "", quoted = false, closed = false;
  const pushCell = () => { row.push(cell); cell = ""; closed = false; };
  const pushRow = () => { pushCell(); rows.push(row); row = []; if (rows.length > 10001) throw new Error("Maximum 10,000 stations."); };
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) { if (ch === '"') { if (text[i+1] === '"') { cell += '"'; i++; } else { quoted = false; closed = true; } } else cell += ch; }
    else if (ch === ',') pushCell();
    else if (ch === '\n' || ch === '\r') { if (ch === '\r' && text[i+1] === '\n') i++; pushRow(); }
    else if (ch === '"' && !cell && !closed) quoted = true;
    else { if (closed || ch === '"') throw new Error("Malformed CSV quoting."); cell += ch; }
  }
  if (quoted) throw new Error("Unclosed CSV quote.");
  if (cell || row.length || closed) pushRow();
  return rows;
}

export function parseGravityCsv(text: string): GravityInput[] {
  const rows = records(text.replace(/^\uFEFF/, ""));
  const header = rows.shift()?.map(s => s.trim()) ?? [];
  if (header.length !== columns.length || new Set(header).size !== columns.length || columns.some(c => !header.includes(c)))
    throw new Error(`CSV columns must be ${columns.join(", ")}.`);
  if (!rows.length) throw new Error("CSV contains no stations.");
  const ids = new Set<string>(), positions = new Set<string>();
  return rows.map((row, i) => {
    if (row.length !== header.length) throw new Error(`Row ${i+2}: wrong column count.`);
    const get = (key: string) => row[header.indexOf(key)].trim();
    const num = (key: string, lo: number, hi = Infinity) => {
      const raw = get(key), value = Number(raw);
      if (!raw || !/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(raw) || !Number.isFinite(value) || value < lo || value > hi)
        throw new Error(`Row ${i+2}: invalid ${key}.`);
      return value;
    };
    const id = get("station_id"), latitude = num("latitude_deg", -90, 90), longitude = num("longitude_deg", -180, 180);
    const position = `${latitude},${Math.abs(latitude) === 90 ? 0 : longitude === 180 ? -180 : longitude}`;
    if (!id || ids.has(id) || positions.has(position)) throw new Error(`Row ${i+2}: duplicate or missing station identity.`);
    ids.add(id); positions.add(position);
    const receiver = num("receiver_height_m", 0, 100000), surface = num("surface_height_m", 0, receiver);
    return { id, latitude, longitude, receiver, surface, gravity: num("gravity_mgal", 0.000001), gravitySigma: num("gravity_sigma_mgal", 0), receiverSigma: num("receiver_sigma_m", 0), surfaceSigma: num("surface_sigma_m", 0), latitudeSigma: num("latitude_sigma_deg", 0) };
  });
}

export function correctGravity(input: GravityInput[], options: GravityOptions): GravityRow[] {
  if (!Number.isFinite(options.density) || options.density < 1 || options.density > 10000 || !Number.isFinite(options.densitySigma) || options.densitySigma < 0 || options.densitySigma > 10000)
    throw new Error("Density and its standard deviation must be within the supported range.");
  const result = input.map(r => {
    const normal = normalGravity(r.latitude, r.receiver), disturbance = r.gravity - normal;
    const bouguer = options.target === "bouguer_disturbance", plate = bouguer ? PLATE*r.surface*options.density : 0;
    const low = Math.max(-90, r.latitude - 1e-4), high = Math.min(90, r.latitude + 1e-4);
    const dlat = (normalGravity(high, r.receiver) - normalGravity(low, r.receiver))/(high-low);
    const h = r.receiver;
    const dh = h < 0.1 ? (-3*normalGravity(r.latitude,h) + 4*normalGravity(r.latitude,h+0.1) - normalGravity(r.latitude,h+0.2))/0.2
      : h > 99999.9 ? (3*normalGravity(r.latitude,h) - 4*normalGravity(r.latitude,h-0.1) + normalGravity(r.latitude,h-0.2))/0.2
      : (normalGravity(r.latitude,h+0.1) - normalGravity(r.latitude,h-0.1))/0.2;
    const components = { observed: r.gravitySigma, latitude: Math.abs(dlat)*r.latitudeSigma, receiver: Math.abs(dh)*r.receiverSigma, surface: bouguer ? PLATE*options.density*r.surfaceSigma : 0, density: bouguer ? PLATE*r.surface*options.densitySigma : 0 };
    const terms = Object.values(components), sigma = options.uncertainty === "independent" ? Math.hypot(...terms) : terms.reduce((a,b) => a+b, 0);
    return { ...r, normal, disturbance, plate, value: disturbance - plate, sigma, components, flagged: false };
  });
  const median = (a: number[]) => { const s = [...a].sort((x,y) => x-y), n = s.length; return n % 2 ? s[(n-1)/2] : (s[n/2-1]+s[n/2])/2; };
  if (result.length >= 5) {
    const center = median(result.map(r => r.value)), mad = median(result.map(r => Math.abs(r.value-center)));
    if (mad > 0) result.forEach(r => { r.flagged = Math.abs(r.value-center)/(1.4826*mad) > 6; });
  }
  if (result.some(r => !Number.isFinite(r.value) || !Number.isFinite(r.sigma))) throw new Error("Non-finite correction result.");
  return result;
}
