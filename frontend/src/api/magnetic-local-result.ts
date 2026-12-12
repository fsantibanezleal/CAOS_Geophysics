import type { MagneticArray, MagneticRow } from "./magnetic-result";

export interface MagneticLocalView {
  schema: "magnetic-local-result-view-1";
  source: { id: string; original_sha256: string; original_bytes: number; scope: string; rights: string };
  generation_sha256: string; configuration_sha256: string;
  quantity: "secondary_enu_nT" | "linear_tmi_nT" | "exact_total_anomaly_nT";
  components: string[]; coordinate_frame: Record<string, unknown>; rows: MagneticRow[];
  mesh: { origin_m: MagneticArray; widths_x_m: MagneticArray; widths_y_m: MagneticArray; widths_z_m: MagneticArray; active: MagneticArray };
  model: { chi_si: MagneticArray; active_indices: MagneticArray; mesh_sha256: string; sha256: string };
  selected: string; candidates: unknown[]; metrics: Record<string, unknown>;
  history: Array<Record<string, unknown>>; diagnostics: Record<string, unknown>;
  claims: Record<string, false>; provenance: Record<string, unknown>;
  sensitivity: null; sensitivity_reason: string; resolution_interpretation: string;
}

function fail(reason: string): never { throw new Error(`Local magnetic result: ${reason}`); }
const isObject = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
const sha256Pattern = /^[0-9a-f]{64}$/;
const MAX_TOTAL_ARRAY_BYTES = 256 * 1024;
const MAX_ORIGINAL_BYTES = 128 * 1024 ** 2;
const exactKeys = (value: Record<string, unknown>, keys: string[], name: string) => {
  if (Object.keys(value).sort().join("\0") !== [...keys].sort().join("\0")) fail(`${name} fields`);
};
const finiteArray = (value: unknown, count: number): value is number[] => Array.isArray(value) && value.length === count && value.every(x => typeof x === "number" && Number.isFinite(x));

async function digest(bytes: Uint8Array) {
  if (!globalThis.crypto?.subtle) fail("SHA-256 requires HTTPS or localhost");
  const data = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes as Uint8Array<ArrayBuffer>));
  return [...data].map(value => value.toString(16).padStart(2, "0")).join("");
}

async function verifyArray(value: unknown, maximumElements: number, maximumBytes: number): Promise<MagneticArray> {
  if (!isObject(value)) fail("array descriptor object");
  const descriptor = value as Record<string, unknown>;
  exactKeys(descriptor, ["dtype", "shape", "data", "sha256"], "array descriptor");
  if (!Array.isArray(descriptor.shape) || !descriptor.shape.length || descriptor.shape.some((x: unknown) => !Number.isSafeInteger(x) || Number(x) < 0) || !Array.isArray(descriptor.data)) fail("array shape");
  const shape = descriptor.shape as number[], values = descriptor.data as unknown[];
  const count = shape.reduce((product, dimension) => product * dimension, 1);
  const width = descriptor.dtype === "bool" ? 1 : 8;
  if (!["float64", "int64", "bool"].includes(String(descriptor.dtype)) || !Number.isSafeInteger(count) || count > maximumElements || count !== values.length || count * width > maximumBytes || typeof descriptor.sha256 !== "string" || !sha256Pattern.test(descriptor.sha256)) fail("array size or descriptor");
  const raw = new Uint8Array(count * width), data = new DataView(raw.buffer);
  values.forEach((item, index) => {
    if (descriptor.dtype === "bool") {
      if (typeof item !== "boolean") fail("boolean array value");
      data.setUint8(index, item ? 1 : 0);
    } else {
      if (typeof item !== "number" || !Number.isFinite(item) || (descriptor.dtype === "int64" && !Number.isSafeInteger(item))) fail("finite numeric array value");
      if (descriptor.dtype === "float64") data.setFloat64(index * 8, item, true);
      else data.setBigInt64(index * 8, BigInt(item), true);
    }
  });
  if (await digest(raw) !== descriptor.sha256) fail("numeric array SHA-256 mismatch");
  return descriptor as unknown as MagneticArray;
}

/** Validate a portable M04 local projection; this does not prove who produced it. */
export async function verifyMagneticLocalView(raw: unknown): Promise<MagneticLocalView> {
  if (!isObject(raw)) fail("root object");
  const document = raw as Record<string, unknown>;
  exactKeys(document, ["schema", "source", "generation_sha256", "configuration_sha256", "quantity", "components", "coordinate_frame", "rows", "mesh", "model", "selected", "candidates", "metrics", "history", "diagnostics", "claims", "provenance", "sensitivity", "sensitivity_reason", "resolution_interpretation"], "root");
  if (document.schema !== "magnetic-local-result-view-1" || !sha256Pattern.test(String(document.generation_sha256)) || !sha256Pattern.test(String(document.configuration_sha256))) fail("schema identity");
  if (!isObject(document.source)) fail("source");
  const source = document.source as Record<string, unknown>;
  exactKeys(source, ["id", "original_sha256", "original_bytes", "scope", "rights"], "source");
  if (typeof source.id !== "string" || !/^[A-Za-z0-9_.-]{1,96}$/.test(source.id) || !sha256Pattern.test(String(source.original_sha256)) || !Number.isSafeInteger(source.original_bytes) || Number(source.original_bytes) < 1 || source.scope !== "complete_acquisition" || typeof source.rights !== "string") fail("source binding");
  if (!isObject(document.coordinate_frame) || document.coordinate_frame.axes !== "ENU" || document.coordinate_frame.coordinate_unit !== "m" || document.coordinate_frame.vertical_positive !== "up") fail("coordinate frame");
  const components = document.quantity === "secondary_enu_nT" ? ["E", "N", "U"] : document.quantity === "linear_tmi_nT" || document.quantity === "exact_total_anomaly_nT" ? ["scalar"] : null;
  const componentNames = components ?? fail("quantity/components");
  if (JSON.stringify(document.components) !== JSON.stringify(componentNames)) fail("quantity/components");
  if (!isObject(document.claims)) fail("claims");
  const claims = document.claims as Record<string, unknown>;
  exactKeys(claims, ["full_method_accepted", "field_source_verified", "geology_truth_known", "online_admitted"], "claims");
  if (Object.values(claims).some(value => value !== false)) fail("non-false scientific claims");
  if (!Array.isArray(document.rows) || document.rows.length < 1 || document.rows.length > 2048) fail("original row count");
  const rowIds = new Set<string>();
  (document.rows as unknown[]).forEach((item, index) => {
    if (!isObject(item)) fail("original row identity or shape");
    const row = item as Record<string, unknown>;
    if (row.row !== index || typeof row.row_id !== "string" || rowIds.has(row.row_id) || typeof row.group_id !== "string" || !finiteArray(row.xyz_m, 3) || !finiteArray(row.observed_nT, componentNames.length) || typeof row.usable !== "boolean" || !["development", "outer"].includes(String(row.role))) fail("original row identity or shape");
    const observed = row.observed_nT as number[];
    rowIds.add(String(row.row_id));
    if (row.predicted_nT === null || row.residual_nT === null) {
      if (row.usable || row.predicted_nT !== null || row.residual_nT !== null) fail("missing prediction state");
    } else {
      const predicted = row.predicted_nT as number[], residual = row.residual_nT as number[];
      if (!finiteArray(predicted, componentNames.length) || !finiteArray(residual, componentNames.length) || residual.some((v, j) => v !== observed[j] - predicted[j])) fail("signed residual consistency");
    }
  });
  if (!isObject(document.mesh) || !isObject(document.model)) fail("mesh/model");
  const mesh = document.mesh as Record<string, unknown>, modelDoc = document.model as Record<string, unknown>;
  exactKeys(mesh, ["origin_m", "widths_x_m", "widths_y_m", "widths_z_m", "active"], "mesh");
  exactKeys(modelDoc, ["chi_si", "active_indices", "mesh_sha256", "sha256"], "model");
  let bytes = 0;
  const check = async (value: unknown, count: number) => { const result = await verifyArray(value, count, MAX_TOTAL_ARRAY_BYTES - bytes); bytes += result.data.length * (result.dtype === "bool" ? 1 : 8); if (bytes > MAX_TOTAL_ARRAY_BYTES) fail("total array bytes"); return result; };
  const origin = await check(mesh.origin_m, 3), x = await check(mesh.widths_x_m, 8192), y = await check(mesh.widths_y_m, 8192), z = await check(mesh.widths_z_m, 8192), active = await check(mesh.active, 8192);
  const model = await check(modelDoc.chi_si, 8192), indices = await check(modelDoc.active_indices, 8192);
  if (origin.dtype !== "float64" || x.dtype !== "float64" || y.dtype !== "float64" || z.dtype !== "float64" || active.dtype !== "bool" || model.dtype !== "float64" || indices.dtype !== "int64" || JSON.stringify(origin.shape) !== "[3]" || x.shape.length !== 1 || y.shape.length !== 1 || z.shape.length !== 1) fail("physical array dtype or shape");
  if (origin.data.length !== 3 || [x, y, z].some(axis => axis.data.length < 1 || axis.data.some(value => Number(value) <= 0))) fail("physical mesh");
  const fullCount = x.data.length * y.data.length * z.data.length;
  if (JSON.stringify(active.shape) !== JSON.stringify([fullCount]) || JSON.stringify(indices.shape) !== JSON.stringify([indices.data.length]) || JSON.stringify(model.shape) !== JSON.stringify([model.data.length]) || active.data.length !== fullCount || JSON.stringify(indices.data) !== JSON.stringify(active.data.flatMap((flag, index) => flag ? [index] : [])) || model.data.length !== indices.data.length || model.data.some(value => Number(value) < 0 || Number(value) > .1) || modelDoc.sha256 !== model.sha256 || !sha256Pattern.test(String(modelDoc.mesh_sha256))) fail("active-cell mapping or model digest");
  if (!Array.isArray(document.candidates) || document.candidates.length !== 16 || !Array.isArray(document.history) || document.history.length > 4096 || !isObject(document.metrics) || !isObject(document.diagnostics) || !isObject(document.provenance) || document.sensitivity !== null || typeof document.sensitivity_reason !== "string" || typeof document.resolution_interpretation !== "string") fail("result evidence envelope");
  return document as unknown as MagneticLocalView;
}

export async function verifyOriginalBytes(file: File, view: MagneticLocalView) {
  if (file.size > MAX_ORIGINAL_BYTES) fail("original file exceeds its 128 MiB limit");
  if (file.size !== view.source.original_bytes || file.size < 1) fail("original file byte count");
  if (await digest(new Uint8Array(await file.arrayBuffer())) !== view.source.original_sha256) fail("original file SHA-256 differs from the result source");
}
