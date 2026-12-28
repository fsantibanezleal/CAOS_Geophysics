/** Client-side M01 land corrections with explicitly supplied height and terrain references. */
export type GravityTarget = "gravity_disturbance" | "bouguer_disturbance" | "terrain_adjusted_disturbance";
export type GravityOptions = { target: GravityTarget; density: number; densitySigma: number; uncertainty: "independent" | "conservative"; heightDatum?: "ellipsoidal" | "orthometric"; geoidModel?: string; terrain?: { density: number; sourceSha256: string; method: string } };
export type GravityInput = { id: string; latitude: number; longitude: number; receiver: number; surface: number; gravity: number; gravitySigma: number; receiverSigma: number; surfaceSigma: number; latitudeSigma: number; geoid?: number; geoidSigma?: number; terrainAddition?: number; terrainSigma?: number };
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
export function csvRecords(text: string, maxDataRows = 10000): string[][] {
  if (!Number.isSafeInteger(maxDataRows) || maxDataRows < 1 || maxDataRows > 25000) throw new Error("Invalid CSV row limit.");
  const rows: string[][] = []; let row: string[] = [], cell = "", quoted = false, closed = false;
  const pushCell = () => { row.push(cell); cell = ""; closed = false; };
  const pushRow = () => { if (rows.length >= maxDataRows + 1) throw new Error(`Maximum ${maxDataRows.toLocaleString("en-US")} data rows.`); pushCell(); rows.push(row); row = []; };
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

export function parseGravityCsv(text: string, options?: Pick<GravityOptions, "heightDatum" | "target">): GravityInput[] {
  const rows = csvRecords(text.replace(/^\uFEFF/, ""));
  const header = rows.shift()?.map(s => s.trim()) ?? [];
  const expected = [...columns, ...(options?.heightDatum === "orthometric" ? ["geoid_m", "geoid_sigma_m"] : []), ...(options?.target === "terrain_adjusted_disturbance" ? ["terrain_residual_mgal", "terrain_sigma_mgal"] : [])];
  if (header.length !== expected.length || new Set(header).size !== expected.length || expected.some(c => !header.includes(c)))
    throw new Error(`CSV columns must be ${expected.join(", ")}.`);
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
    const geoid = options?.heightDatum === "orthometric" ? num("geoid_m", -100000, 100000) : 0;
    const receiver = num("receiver_height_m", -100000, 100000), surface = num("surface_height_m", -100000, 100000);
    if (surface + geoid < 0 || receiver < surface || receiver + geoid > 100000) throw new Error(`Row ${i+2}: converted heights must be on or above the ellipsoid and receiver on or above surface.`);
    return { id, latitude, longitude, receiver, surface, gravity: num("gravity_mgal", 0.000001), gravitySigma: num("gravity_sigma_mgal", 0), receiverSigma: num("receiver_sigma_m", 0), surfaceSigma: num("surface_sigma_m", 0), latitudeSigma: num("latitude_sigma_deg", 0),
      ...(options?.heightDatum === "orthometric" ? { geoid, geoidSigma: num("geoid_sigma_m", 0) } : {}),
      ...(options?.target === "terrain_adjusted_disturbance" ? { terrainAddition: num("terrain_residual_mgal", -Infinity), terrainSigma: num("terrain_sigma_mgal", 0) } : {}) };
  });
}

export function correctGravity(input: GravityInput[], options: GravityOptions): GravityRow[] {
  if (!Number.isFinite(options.density) || options.density < 1 || options.density > 10000 || !Number.isFinite(options.densitySigma) || options.densitySigma < 0 || options.densitySigma > 10000)
    throw new Error("Density and its standard deviation must be within the supported range.");
  const terrain = options.target === "terrain_adjusted_disturbance";
  if (options.heightDatum === "orthometric" && !options.geoidModel?.trim()) throw new Error("Geoid model reference required for orthometric heights.");
  if (terrain && (options.uncertainty !== "conservative" || !options.terrain || options.terrain.density !== options.density || !/^[a-f0-9]{64}$/.test(options.terrain.sourceSha256) || !options.terrain.method.trim()))
    throw new Error("Terrain requires a matching plate density, source SHA-256, method and conservative uncertainty.");
  const result = input.map(r => {
    const orthometric = options.heightDatum === "orthometric";
    if (orthometric && (!Number.isFinite(r.geoid) || !Number.isFinite(r.geoidSigma) || r.geoidSigma! < 0)) throw new Error("Explicit geoid height and uncertainty required.");
    if (terrain && (!Number.isFinite(r.terrainAddition) || !Number.isFinite(r.terrainSigma) || r.terrainSigma! < 0)) throw new Error("Explicit signed terrain residual and uncertainty required.");
    const geoid = orthometric ? r.geoid! : 0, h = r.receiver + geoid, surface = r.surface + geoid;
    if (surface < 0 || h < surface) throw new Error("Converted land and receiver heights are outside the supported range.");
    const normal = normalGravity(r.latitude, h), disturbance = r.gravity - normal;
    const bouguer = options.target !== "gravity_disturbance", plate = bouguer ? PLATE*surface*options.density : 0;
    const low = Math.max(-90, r.latitude - 1e-4), high = Math.min(90, r.latitude + 1e-4);
    const dlat = (normalGravity(high, h) - normalGravity(low, h))/(high-low);
    const dh = h < 0.1 ? (-3*normalGravity(r.latitude,h) + 4*normalGravity(r.latitude,h+0.1) - normalGravity(r.latitude,h+0.2))/0.2
      : h > 99999.9 ? (3*normalGravity(r.latitude,h) - 4*normalGravity(r.latitude,h-0.1) + normalGravity(r.latitude,h-0.2))/0.2
      : (normalGravity(r.latitude,h+0.1) - normalGravity(r.latitude,h-0.1))/0.2;
    const dSurface = bouguer ? -PLATE*options.density : 0;
    const components = { observed: r.gravitySigma, latitude: Math.abs(dlat)*r.latitudeSigma, receiver: Math.abs(dh)*r.receiverSigma, surface: Math.abs(dSurface)*r.surfaceSigma, density: bouguer ? PLATE*surface*options.densitySigma : 0, geoid: orthometric ? Math.abs(-dh+dSurface)*r.geoidSigma! : 0, terrain: terrain ? r.terrainSigma! : 0 };
    const terms = Object.values(components), sigma = options.uncertainty === "independent" ? Math.hypot(...terms) : terms.reduce((a,b) => a+b, 0);
    return { ...r, normal, disturbance, plate, value: disturbance - plate + (terrain ? r.terrainAddition! : 0), sigma, components, flagged: false };
  });
  const median = (a: number[]) => { const s = [...a].sort((x,y) => x-y), n = s.length; return n % 2 ? s[(n-1)/2] : (s[n/2-1]+s[n/2])/2; };
  if (result.length >= 5) {
    const center = median(result.map(r => r.value)), mad = median(result.map(r => Math.abs(r.value-center)));
    if (mad > 0) result.forEach(r => { r.flagged = Math.abs(r.value-center)/(1.4826*mad) > 6; });
  }
  if (result.some(r => !Number.isFinite(r.value) || !Number.isFinite(r.sigma))) throw new Error("Non-finite correction result.");
  return result;
}
