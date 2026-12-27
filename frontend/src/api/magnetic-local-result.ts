import type { MagneticArray, MagneticRow } from "./magnetic-result";

export interface MagneticLocalView {
  schema: "magnetic-local-result-view-1" | "magnetic-local-result-view-2";
  source: { id: string; original_sha256: string; original_bytes: number; scope: string; rights: string };
  generation_sha256: string; configuration_sha256: string;
  quantity: "secondary_enu_nT" | "linear_tmi_nT" | "exact_total_anomaly_nT";
  components: string[]; coordinate_frame: Record<string, unknown>; rows: MagneticRow[];
  mesh: { origin_m: MagneticArray; widths_x_m: MagneticArray; widths_y_m: MagneticArray; widths_z_m: MagneticArray; active: MagneticArray };
  model: { chi_si: MagneticArray; active_indices: MagneticArray; mesh_sha256: string; sha256: string };
  selected: string; candidates: unknown[]; metrics: Record<string, unknown>;
  history: Array<Record<string, unknown>>; diagnostics: Record<string, unknown>;
  claims: Record<string, false>; provenance: Record<string, unknown>;
  sensitivity: { kind: "development_column_l2"; physical_nT_per_si: MagneticArray; whitened_per_si: MagneticArray } | null;
  sensitivity_reason: string; resolution_interpretation: string;
}

export interface MagneticResolutionArrays {
  free_indices: MagneticArray | null; selected_indices: MagneticArray;
  point_spread: MagneticArray; matrix: MagneticArray | null;
  diagonal: MagneticArray | null; singular_values: MagneticArray | null;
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
  // Every exported descriptor is a flat physical vector. Reject high-rank
  // shapes before walking attacker-controlled dimensions or allocating bytes.
  if (!Array.isArray(descriptor.shape) || descriptor.shape.length !== 1 || descriptor.shape.some((x: unknown) => !Number.isSafeInteger(x) || Number(x) < 0) || !Array.isArray(descriptor.data)) fail("array shape");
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
  if (!["magnetic-local-result-view-1", "magnetic-local-result-view-2"].includes(String(document.schema)) || !sha256Pattern.test(String(document.generation_sha256)) || !sha256Pattern.test(String(document.configuration_sha256))) fail("schema identity");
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
  const rows = document.rows as MagneticRow[];
  const rowIds = new Set<string>();
  rows.forEach((item, index) => {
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
  if (!Array.isArray(document.candidates) || document.candidates.length !== 16 || !Array.isArray(document.history) || document.history.length > 4096 || !isObject(document.metrics) || !isObject(document.diagnostics) || !isObject(document.provenance) || typeof document.sensitivity_reason !== "string" || typeof document.resolution_interpretation !== "string") fail("result evidence envelope");
  if (document.sensitivity !== null) {
    if (document.schema !== "magnetic-local-result-view-2" || !isObject(document.sensitivity)) fail("sensitivity schema");
    const sensitivity = document.sensitivity as Record<string, unknown>;
    exactKeys(sensitivity, ["kind", "physical_nT_per_si", "whitened_per_si"], "sensitivity");
    if (sensitivity.kind !== "development_column_l2") fail("sensitivity kind");
    for (const value of [sensitivity.physical_nT_per_si, sensitivity.whitened_per_si]) {
      const vector = await check(value, model.data.length);
      if (vector.dtype !== "float64" || JSON.stringify(vector.shape) !== JSON.stringify([model.data.length]) || vector.data.some(v => Number(v) < 0)) fail("sensitivity active-cell vector");
    }
  }
  const candidates = document.candidates as unknown[];
  const candidateIds = new Set<string>();
  const betaLevels = [0.0001, 0.001, 0.01, 0.1, 1, 10, 100, 1000];
  const candidateById = new Map<string, Record<string, unknown>>();
  for (const [index, item] of candidates.entries()) {
    if (!isObject(item)) fail("candidate record");
    const candidate = item as Record<string, unknown>;
    exactKeys(candidate, ["id", "beta", "penalty", "folds", "status", "score"], "candidate");
    const expectedBeta = betaLevels[Math.floor(index / 2)];
    const expectedPenalty = index % 2 ? "sparse_smallness" : "l2";
    if (typeof candidate.id !== "string" || !/^[A-Za-z0-9_.-]{1,96}$/.test(candidate.id) || candidateIds.has(candidate.id) || candidate.beta !== expectedBeta || candidate.penalty !== expectedPenalty || !Array.isArray(candidate.folds) || candidate.folds.length !== 3) fail("candidate record values");
    let complete = true, scorePhi = 0, scoreComponents = 0;
    for (const [foldIndex, foldValue] of candidate.folds.entries()) {
      if (!isObject(foldValue)) fail("candidate fold record");
      const fold = foldValue as Record<string, unknown>;
      exactKeys(fold, ["fold", "status", "reason", "n_rows", "n_components", "phi_d", "rms_nT", "normalized_rms", "kkt_inf", "model_sha256"], "candidate fold");
      if (fold.fold !== foldIndex) fail("candidate fold order");
      if (fold.status === "failed") {
        complete = false;
        if (typeof fold.reason !== "string" || !fold.reason.trim() || fold.n_rows !== 0 || fold.n_components !== 0 || [fold.phi_d, fold.rms_nT, fold.normalized_rms, fold.kkt_inf, fold.model_sha256].some(value => value !== null)) fail("failed candidate fold");
      } else if (fold.status === "converged") {
        if (fold.reason !== null || !Number.isSafeInteger(fold.n_rows) || Number(fold.n_rows) < 1 || !Number.isSafeInteger(fold.n_components) || Number(fold.n_components) < Number(fold.n_rows) || Number(fold.n_components) % Number(fold.n_rows) !== 0 || [fold.phi_d, fold.rms_nT, fold.normalized_rms, fold.kkt_inf].some(value => typeof value !== "number" || !Number.isFinite(value) || value < 0) || !sha256Pattern.test(String(fold.model_sha256))) fail("converged candidate fold");
        scorePhi += Number(fold.phi_d);
        scoreComponents += Number(fold.n_components);
      } else fail("candidate fold status");
    }
    const expectedScore = complete && scoreComponents > 0 ? scorePhi / scoreComponents : null;
    if (candidate.status !== (complete ? "complete" : "failed") || (expectedScore === null ? candidate.score !== null : typeof candidate.score !== "number" || !Number.isFinite(candidate.score) || !Number.isFinite(expectedScore) || Math.abs(candidate.score - expectedScore) > 2e-13 * Math.max(1, Math.abs(expectedScore)))) fail("candidate score or status");
    candidateIds.add(candidate.id);
    candidateById.set(candidate.id, candidate);
  }
  if (typeof document.selected !== "string" || !candidateIds.has(document.selected)) fail("selected candidate reference");
  const metrics = document.metrics as Record<string, unknown>;
  exactKeys(metrics, ["development", "outer", "l2_baseline", "sparse_comparison"], "metrics");
  const expectedMetricKeys = ["n_rows", "n_components", "phi_d", "rms_nT", "normalized_rms"];
  for (const name of ["development", "outer"] as const) {
    const metric = metrics[name];
    if (!isObject(metric)) fail(`${name} metrics`);
    exactKeys(metric, expectedMetricKeys, `${name} metrics`);
    if (!Number.isSafeInteger(metric.n_rows) || Number(metric.n_rows) < 1 || !Number.isSafeInteger(metric.n_components) || metric.n_components !== Number(metric.n_rows) * componentNames.length || [metric.phi_d, metric.rms_nT, metric.normalized_rms].some(value => typeof value !== "number" || !Number.isFinite(value) || value < 0)) fail(`${name} metric values`);
    const scored = rows.filter(row => row.role === name && row.usable && Array.isArray(row.residual_nT));
    if (metric.n_rows !== scored.length) fail(`${name} metrics row linkage`);
    const residuals = scored.flatMap(row => row.residual_nT ?? []);
    if (residuals.length !== metric.n_components) fail(`${name} metrics component linkage`);
    const reproducedRms = Math.sqrt(residuals.reduce((sum, value) => sum + value * value, 0) / residuals.length);
    const rmsTolerance = 1e-12 * Math.max(1, reproducedRms, Number(metric.rms_nT));
    if (Math.abs(Number(metric.rms_nT) - reproducedRms) > rmsTolerance) fail(`${name} RMS does not match linked residual rows`);
  }
  for (const key of ["l2_baseline", "sparse_comparison"] as const) {
    const penalty = key === "l2_baseline" ? "l2" : "sparse_smallness";
    if (metrics[key] !== null && (typeof metrics[key] !== "string" || !candidateIds.has(metrics[key]) || candidateById.get(metrics[key])?.penalty !== penalty)) fail("comparison candidate reference");
  }
  const outerMetric = metrics.outer as Record<string, unknown>;
  if (outerMetric.n_rows !== rows.filter(row => row.role === "outer").length) fail("outer metric row count");
  for (const [index, item] of (document.history as unknown[]).entries()) {
    if (!isObject(item)) fail("history record");
    const record = item as Record<string, unknown>;
    exactKeys(record, ["candidate", "fold", "phase", "outer_iteration", "inner_iteration", "beta", "epsilon_q", "phi_d", "phi_regularizer", "objective", "kkt_inf", "model_sha256", "status"], `history ${index}`);
    if (typeof record.candidate !== "string" || !candidateIds.has(record.candidate) || !Number.isSafeInteger(record.fold) || ![-1, 0, 1, 2].includes(Number(record.fold)) || !["l2", "irls_surrogate", "irls_fixed"].includes(String(record.phase)) || !Number.isSafeInteger(record.outer_iteration) || Number(record.outer_iteration) < 0 || !Number.isSafeInteger(record.inner_iteration) || Number(record.inner_iteration) < 0 || !["iterating", "converged", "failed"].includes(String(record.status)) || !sha256Pattern.test(String(record.model_sha256)) || [record.beta, record.epsilon_q, record.phi_d, record.phi_regularizer, record.objective, record.kkt_inf].some(value => typeof value !== "number" || !Number.isFinite(value) || value < 0) || record.beta !== candidateById.get(record.candidate)?.beta || ((record.phase === "l2") !== (record.epsilon_q === 0)) || Math.abs(Number(record.objective) - (Number(record.phi_d) + Number(record.beta) * Number(record.phi_regularizer))) > 2e-12 * Math.max(1, Math.abs(Number(record.objective)))) fail("history record values");
  }
  const diagnostics = document.diagnostics as Record<string, unknown>;
  exactKeys(diagnostics, ["reason", "resolution_kind", "resolution_arrays", "resources"], "diagnostics");
  if (diagnostics.reason !== null || !["none", "local_fixed_objective"].includes(String(diagnostics.resolution_kind))) fail("resolution state");
  if (diagnostics.resolution_kind === "none") {
    if (diagnostics.resolution_arrays !== null) fail("unexpected resolution arrays");
  } else {
    if (!isObject(diagnostics.resolution_arrays)) fail("resolution arrays");
    const arrays = diagnostics.resolution_arrays as Record<string, unknown>;
    exactKeys(arrays, ["free_indices", "selected_indices", "point_spread", "matrix", "diagonal", "singular_values"], "resolution arrays");
    const a = indices.data.length, k = Math.min(a, 8);
    const vector = async (value: unknown, length: number, dtype: string) => {
      const result = await check(value, length);
      if (result.dtype !== dtype || result.data.length !== length) fail("resolution array dtype or size");
      return result.data.map(Number);
    };
    const selectedIndices = await vector(arrays.selected_indices, k, "int64");
    if (selectedIndices.some((value, i) => value !== (a <= 8 ? i : Math.floor(i * (a - 1) / 7)))) fail("resolution selected indices");
    let free: number[] = [];
    if (arrays.free_indices !== null) {
      if (!isObject(arrays.free_indices) || !Array.isArray(arrays.free_indices.data)) fail("resolution free indices");
      const count = (arrays.free_indices as Record<string, unknown>).data as unknown[];
      if (count.length < 1 || count.length > a) fail("resolution free count");
      free = await vector(arrays.free_indices, count.length, "int64");
      if (free.some((value, i) => value < 0 || value >= a || (i > 0 && value <= free[i - 1]))) fail("resolution free indices order");
    }
    const point = await vector(arrays.point_spread, a * k, "float64");
    const freeSet = new Set(free);
    if (point.some((value, i) => !freeSet.has(Math.floor(i / k)) && value !== 0)) fail("resolution locked rows");
    if (a <= 64) {
      const matrix = await vector(arrays.matrix, a * a, "float64");
      const diagonal = await vector(arrays.diagonal, a, "float64");
      if (diagonal.some((v, i) => v !== matrix[i * a + i]) || matrix.some((v, i) => !freeSet.has(Math.floor(i / a)) && v !== 0)
          || point.some((v, i) => v !== matrix[Math.floor(i / k) * a + selectedIndices[i % k]])) fail("resolution matrix linkage");
      if (free.length) {
        const singular = await vector(arrays.singular_values, free.length, "float64");
        if (singular.some((v, i) => v < 0 || (i > 0 && v > singular[i - 1]))) fail("resolution singular values");
      } else if (arrays.singular_values !== null) fail("all-bound singular values");
    } else if ([arrays.matrix, arrays.diagonal, arrays.singular_values].some(value => value !== null)) fail("dense resolution exceeds limit");
  }
  if (diagnostics.resources !== null) {
    if (!isObject(diagnostics.resources)) fail("resolution resources");
    const resources = diagnostics.resources as Record<string, unknown>;
    exactKeys(resources, ["wall_s", "cpu_s", "peak_rss_bytes", "peak_private_bytes", "scratch_bytes"], "resources");
    if (Object.values(resources).some(v => typeof v !== "number" || !Number.isFinite(v) || v < 0)) fail("resolution resources");
  }
  const provenance = document.provenance as Record<string, unknown>;
  exactKeys(provenance, ["seal_sha256", "source_record_sha256", "observations_sha256", "noise_sha256", "optimizer_source", "engine_epoch"], "provenance");
  for (const key of ["seal_sha256", "source_record_sha256", "observations_sha256", "noise_sha256", "optimizer_source"] as const) if (!sha256Pattern.test(String(provenance[key]))) fail("provenance digest");
  if (typeof provenance.engine_epoch !== "string" || provenance.engine_epoch.length > 4096) fail("engine epoch");
  return document as unknown as MagneticLocalView;
}

export async function verifyOriginalBytes(file: File, view: MagneticLocalView) {
  if (file.size > MAX_ORIGINAL_BYTES) fail("original file exceeds its 128 MiB limit");
  if (file.size !== view.source.original_bytes || file.size < 1) fail("original file byte count");
  if (await digest(new Uint8Array(await file.arrayBuffer())) !== view.source.original_sha256) fail("original file SHA-256 differs from the result source");
}
