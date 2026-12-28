/** Browser custody inspection of a native M02 seal. No numeric gravity is decoded. */
export type LocalFile = { name: string; size: number; arrayBuffer(): Promise<ArrayBuffer> };
type Obj = Record<string, unknown>;
export type M02Station = { id: string; group: string; x: number; y: number; z: number; partition: "development" | "outer" | "embargo" | "excluded"; validationFold: number | null };
export type M02Inspection = {
  sourceId: string; rights: string; quantity: string; unit: string; positive: string;
  rawSha256: string; rawBytes: number; sealSha256: string; planSha256: string;
  noiseKind: string; noiseBasis: string; covarianceSha256: string | null; stations: M02Station[];
};

const topics = ["rights", "geometry", "processing", "uncertainty", "background", "prior", "independence"] as const;
const roles: Record<typeof topics[number], string[]> = {
  rights: ["licence"], geometry: ["survey_geometry", "transform"], processing: ["correction_history", "parent_lineage"],
  uncertainty: ["uncertainty_model"], background: ["background_definition"], prior: ["prior_basis"], independence: ["split_basis"],
};
const hashPattern = /^[0-9a-f]{64}$/;
const fail = (message: string): never => { throw new Error(message); };
const object = (value: unknown, label: string): Obj =>
  value !== null && typeof value === "object" && !Array.isArray(value) ? value as Obj : fail(label + ": object required");
const hash = (value: unknown, label: string): string =>
  typeof value === "string" && hashPattern.test(value) ? value : fail(label + ": SHA-256 required");
const text = (value: unknown, label: string): string =>
  typeof value === "string" && value.length > 0 && value.length <= 1024 ? value : fail(label + ": text required");
const encoder = new TextEncoder();
async function sha(bytes: ArrayBuffer | Uint8Array<ArrayBuffer>): Promise<string> {
  const result = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(result), n => n.toString(16).padStart(2, "0")).join("");
}
async function read(file: LocalFile, limit: number): Promise<ArrayBuffer> {
  if (!file.size || file.size > limit) fail(file.name + ": file exceeds size limit or is empty");
  const raw = await file.arrayBuffer();
  if (raw.byteLength !== file.size) fail(file.name + ": size changed");
  return raw;
}
function json(raw: ArrayBuffer, label: string): Obj {
  try { return object(JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(raw)), label); }
  catch { return fail(label + ": valid UTF-8 JSON object required"); }
}
function csv(raw: ArrayBuffer): string[][] {
  const s = new TextDecoder("utf-8", { fatal: true }).decode(raw);
  if (s.includes("\r") || s.startsWith("\uFEFF") || !s.endsWith("\n")) fail("Geometry CSV: use UTF-8 and LF endings");
  const rows: string[][] = []; let row: string[] = [], cell = "", quoted = false, closed = false;
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (quoted) {
      if (c === '"') { if (s[i + 1] === '"') { cell += '"'; i++; } else { quoted = false; closed = true; } }
      else cell += c;
    } else if (c === '"' && !cell && !closed) quoted = true;
    else if (c === "," || c === "\n") {
      row.push(cell); cell = ""; closed = false;
      if (c === "\n") { rows.push(row); row = []; if (rows.length > 2049) fail("Geometry CSV: row limit exceeded"); }
    } else {
      if (closed || c === '"') fail("Geometry CSV: invalid quoting");
      cell += c;
    }
  }
  if (quoted || row.length || cell) fail("Geometry CSV: incomplete row");
  return rows;
}
const decimal = (s: string): number => {
  if (!/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?$/.test(s) || !Number.isFinite(Number(s)))
    fail("Geometry CSV: finite decimal coordinates and background required");
  return Number(s);
};
function indices(value: unknown, n: number, label: string): number[] {
  if (!Array.isArray(value) || value.some(v => !Number.isSafeInteger(v) || v < 0 || v >= n) ||
      new Set(value).size !== value.length) fail(label + ": invalid row indices");
  return value as number[];
}

export async function inspectM02FieldSeal(metadata: LocalFile, geometry: LocalFile, seal: LocalFile, evidence: LocalFile[]): Promise<M02Inspection> {
  if (evidence.length > 32 || evidence.reduce((a, f) => a + f.size, 0) > 64 * 1024 ** 2)
    fail("Evidence: at most 32 files and 64 MiB total");
  const files = new Map<string, LocalFile>();
  for (const f of evidence) { if (files.has(f.name)) fail("Evidence: duplicate file name"); files.set(f.name, f); }
  const [mraw, graw, sraw] = await Promise.all([read(metadata, 1048576), read(geometry, 4194304), read(seal, 1048576)]);
  const meta = json(mraw, "Metadata"), source = object(meta.source, "Source"), noise = object(meta.noise, "Noise");
  const receipt = json(sraw, "Seal"), declared = object(meta.evidence, "Evidence");
  if (meta.schema !== "gravity-m02-field-metadata-1" || receipt.schema !== "gravity-m02-field-seal-1")
    fail("Use M02 field metadata and a native geometry seal");
  if (!["field", "user_upload"].includes(String(source.source_kind)) ||
      !["m01_declared_derivative", "provider_declared_derivative"].includes(String(source.processing_kind)) ||
      source.quantity !== "processed_gravity_anomaly" ||
      !["private_only", "derivative_only", "redistributable_declared"].includes(String(source.rights)) ||
      !["mGal", "microGal", "m/s2"].includes(String(source.original_acceleration_unit)) ||
      !["up", "down"].includes(String(source.original_vertical_positive)) ||
      !["measured_gaussian", "propagated_independent_gaussian"].includes(String(noise.basis)) ||
      noise.cross_partition_dependence !== "declared_absent" ||
      !["diagonal_sd", "full_covariance"].includes(String(noise.kind)))
    fail("Source or uncertainty is ineligible. Supply documented measured or propagated uncertainty and independent partitions.");
  if (receipt.metadata_sha256 !== await sha(mraw) || receipt.geometry_sha256 !== await sha(graw))
    fail("Seal does not match metadata or geometry. Recover the original files or start a new study.");
  const sealHash = hash(receipt.seal_sha256, "Seal");
  const sealText = new TextDecoder("utf-8", { fatal: true }).decode(sraw);
  const token = ',"seal_sha256":"' + sealHash + '"';
  if (sealText.split(token).length !== 2 || await sha(encoder.encode(sealText.replace(token, ""))) !== sealHash)
    fail("Seal checksum mismatch. Use the unchanged native seal.");
  const rawHash = hash(source.raw_sha256, "Source");
  if (!Number.isSafeInteger(source.raw_bytes) || Number(source.raw_bytes) < 1 || Number(source.raw_bytes) > 4194304)
    fail("Source: acquisition size outside intake limit");
  const sourceId = text(source.source_id, "Source ID");
  const checked = new Set<string>();
  let covarianceSha256: string | null = null;
  for (const topic of topics) {
    const digest = hash(declared[topic], topic);
    if (object(receipt.evidence, "Seal evidence")[topic] !== digest) fail(topic + ": seal evidence mismatch");
    const file = files.get(digest + ".json") ?? fail(topic + ": missing evidence record " + digest + ".json");
    const bytes = await read(file, 1048576);
    if (await sha(bytes) !== digest) fail(topic + ": evidence digest mismatch");
    const record = json(bytes, topic), attachments = object(record.attachments, topic + " attachments");
    if (record.schema !== "gravity-m02-field-evidence-1" || record.topic !== topic ||
        record.source_id !== sourceId || record.raw_sha256 !== rawHash) fail(topic + ": source binding mismatch");
    if (topic === "processing" && source.processing_sha256 !== digest || topic === "geometry" && source.transform_sha256 !== digest)
      fail(topic + ": source evidence hash mismatch");
    const details = object(record.details, topic + " details");
    if (topic === "rights" && details.rights !== source.rights) fail("Rights evidence differs from metadata");
    if (topic === "geometry" && (details.geometry_sha256 !== receipt.geometry_sha256 ||
        details.horizontal_reference !== source.horizontal_reference || details.vertical_reference !== source.vertical_reference))
      fail("Geometry evidence differs from the sealed geometry or datums");
    if (topic === "processing") {
      if (details.processing_kind !== source.processing_kind || details.quantity !== source.quantity ||
          details.reference_description !== source.reference_description) fail("Processing evidence differs from metadata");
      const recipe = object(details.normalization, "Normalization"), corrections = object(details.corrections, "Corrections");
      const factors: Record<string, number> = { mGal: 1, microGal: .001, "m/s2": 100000 };
      if (recipe.input_unit !== source.original_acceleration_unit || recipe.input_positive !== source.original_vertical_positive ||
          recipe.output_unit !== "mGal" || recipe.output_positive !== "up" ||
          recipe.factor !== factors[String(source.original_acceleration_unit)] * (source.original_vertical_positive === "up" ? 1 : -1))
        fail("Processing normalization differs from the declared unit or sign");
      for (const key of ["normal_gravity", "tide", "drift", "elevation", "plate", "terrain", "reference"]) {
        const correction = object(corrections[key], key);
        if (!["applied_upstream", "not_applicable"].includes(String(correction.state))) fail(key + ": unresolved correction");
        text(correction.basis, key + " basis");
      }
    }
    if (topic === "uncertainty") {
      for (const key of ["kind", "basis", "citation", "cross_partition_dependence"])
        if (details[key] !== noise[key]) fail("Uncertainty evidence differs from metadata");
      if (details.original_unit !== source.original_acceleration_unit) fail("Uncertainty unit differs from acquisition");
      covarianceSha256 = noise.kind === "full_covariance" ? hash(details.covariance_sha256, "Covariance") : null;
      if (noise.kind === "diagonal_sd" && details.covariance_sha256 !== null) fail("Unexpected covariance declaration");
    }
    for (const role of roles[topic]) {
      const attachment = hash(attachments[role], topic + "." + role);
      if (checked.has(attachment)) continue;
      const supporting = files.get(attachment + ".bin") ?? fail(topic + ": missing supporting file " + attachment + ".bin");
      if (await sha(await read(supporting, 16777216)) !== attachment) fail(topic + ": supporting file digest mismatch");
      checked.add(attachment);
    }
  }
  const rows = csv(graw);
  const header = "station_id,group_id,east_m,north_m,up_m,excluded,reason,background_mgal_up";
  if (rows.shift()?.join(",") !== header || !rows.length) fail("Geometry CSV: incorrect header or empty survey");
  const parts = new Map<number, M02Station["partition"]>();
  for (const part of ["development", "outer", "embargo"] as const) {
    for (const i of indices(receipt[part + "_rows"], rows.length, part)) {
      if (parts.has(i)) fail("Seal: overlapping partitions");
      parts.set(i, part);
    }
  }
  if (![...parts.values()].includes("development") || ![...parts.values()].includes("outer")) fail("Seal: missing development or outer rows");
  const folds = receipt.folds;
  if (!Array.isArray(folds) || folds.length !== 3) fail("Seal: three development folds required");
  const validation = new Map<number, number>();
  for (const [index, rawFold] of (folds as unknown[]).entries()) {
    const fold = object(rawFold, "Fold");
    if (fold.fold !== index) fail("Seal: invalid fold index");
    const used = new Set<number>();
    for (const key of ["fit_rows", "validation_rows", "buffer_rows"]) {
      for (const row of indices(fold[key], rows.length, key)) {
        if (parts.get(row) !== "development" || used.has(row)) fail("Seal: fold crosses or overlaps partitions");
        used.add(row);
        if (key === "validation_rows") {
          if (validation.has(row)) fail("Seal: overlapping validation folds");
          validation.set(row, index);
        }
      }
    }
    if (used.size !== [...parts.values()].filter(part => part === "development").length) fail("Seal: incomplete fold");
  }
  if (validation.size !== [...parts.values()].filter(part => part === "development").length) fail("Seal: incomplete validation coverage");
  const ids = new Set<string>(), positions = new Set<string>();
  const stations = rows.map((row, i): M02Station => {
    if (row.length !== 8 || !/^[A-Za-z0-9_.:-]{1,128}$/.test(row[0]) || !/^[A-Za-z0-9_.:-]{1,128}$/.test(row[1]) ||
        !["true", "false"].includes(row[5]) || (row[5] === "true") !== !!row[6].trim()) fail("Geometry CSV: invalid station or exclusion reason");
    const [x, y, z] = row.slice(2, 5).map(decimal); decimal(row[7]);
    const position = [x, y, z].join(",");
    if (ids.has(row[0]) || positions.has(position)) fail("Geometry CSV: duplicate station or position");
    ids.add(row[0]); positions.add(position);
    if (row[5] === "true" && parts.has(i) || row[5] === "false" && !parts.has(i)) fail("Seal: row mask mismatch");
    return { id: row[0], group: row[1], x, y, z, partition: parts.get(i) ?? "excluded", validationFold: validation.get(i) ?? null };
  });
  return { sourceId, rights: text(source.rights, "Rights"), quantity: text(source.quantity, "Quantity"),
    unit: text(source.original_acceleration_unit, "Unit"), positive: text(source.original_vertical_positive, "Sign"),
    rawSha256: rawHash, rawBytes: Number(source.raw_bytes), sealSha256: sealHash, planSha256: hash(receipt.plan_sha256, "Plan"),
    noiseKind: String(noise.kind), noiseBasis: String(noise.basis), covarianceSha256, stations };
}

/** Hash bytes only. This does not parse, score or validate uncertainty. */
export async function checkM02Acquisition(file: LocalFile, inspection: M02Inspection, covariance?: LocalFile | null) {
  if (inspection.covarianceSha256) {
    if (!covariance || await sha(await read(covariance, 8388608)) !== inspection.covarianceSha256)
      fail("Supply the exact covariance JSON bound by the uncertainty evidence.");
  } else if (covariance) fail("Diagonal SD intake must not include a covariance file.");
  if (file.size !== inspection.rawBytes || await sha(await read(file, 4194304)) !== inspection.rawSha256)
    fail("Acquisition differs from the sealed source identity. Recover the original bytes.");
}
