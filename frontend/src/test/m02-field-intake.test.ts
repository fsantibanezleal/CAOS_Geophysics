import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { checkM02Acquisition, inspectM02FieldSeal, type LocalFile } from "../api/m02-field-intake";

const sha = (s: string | ArrayBuffer) => createHash("sha256").update(typeof s === "string" ? s : Buffer.from(s)).digest("hex");
function file(name: string, data: string): LocalFile {
  const bytes = new TextEncoder().encode(data);
  return { name, size: bytes.length, arrayBuffer: async () => bytes.buffer };
}
/** Structural custody control only, never measured field evidence. */
function control() {
  const topics = { rights: ["licence"], geometry: ["survey_geometry", "transform"],
    processing: ["correction_history", "parent_lineage"], uncertainty: ["uncertainty_model"],
    background: ["background_definition"], prior: ["prior_basis"], independence: ["split_basis"] };
  const acquisition = "Authored bytes, not a field survey";
  const artifact = "Authored supporting bytes";
  const artifactHash = sha(artifact), rawHash = sha(acquisition);
  const noise = { kind: "diagonal_sd", basis: "measured_gaussian", citation: "Structural control", cross_partition_dependence: "declared_absent" };
  const geometry = "station_id,group_id,east_m,north_m,up_m,excluded,reason,background_mgal_up\n" +
    Array.from({ length: 151 }, (_, i) => `s${i},g${i},${i},${i % 7},100,false,,0\n`).join("");
  const source = { source_id: "control", source_kind: "user_upload", rights: "private_only", quantity: "processed_gravity_anomaly",
    processing_kind: "provider_declared_derivative", reference_description: "Authored control",
    horizontal_reference: "Authored ENU", vertical_reference: "Authored plane",
    original_acceleration_unit: "mGal", original_vertical_positive: "up", raw_sha256: rawHash, raw_bytes: Buffer.byteLength(acquisition) };
  const details: Record<string, unknown> = {
    rights: { rights: source.rights }, geometry: { geometry_sha256: sha(geometry),
      horizontal_reference: source.horizontal_reference, vertical_reference: source.vertical_reference },
    processing: { processing_kind: source.processing_kind, quantity: source.quantity, reference_description: source.reference_description,
      normalization: { input_unit: "mGal", input_positive: "up", output_unit: "mGal", output_positive: "up", factor: 1 },
      corrections: Object.fromEntries(["normal_gravity", "tide", "drift", "elevation", "plate", "terrain", "reference"]
        .map(k => [k, { state: "not_applicable", basis: "Structural control" }])) },
    uncertainty: { ...noise, original_unit: "mGal", covariance_sha256: null }, background: {}, prior: {}, independence: {},
  };
  const evidence: LocalFile[] = [], hashes: Record<string, string> = {};
  for (const [topic, names] of Object.entries(topics)) {
    const record = JSON.stringify({ schema: "gravity-m02-field-evidence-1", topic, source_id: "control",
      raw_sha256: rawHash, attachments: Object.fromEntries(names.map(name => [name, artifactHash])),
      details: details[topic] });
    hashes[topic] = sha(record); evidence.push(file(hashes[topic] + ".json", record));
  }
  evidence.push(file(artifactHash + ".bin", artifact));
  const metadata = JSON.stringify({ schema: "gravity-m02-field-metadata-1",
    source: { ...source, processing_sha256: hashes.processing, transform_sha256: hashes.geometry },
    noise, evidence: hashes });
  const development = Array.from({ length: 120 }, (_, i) => i);
  const body = { schema: "gravity-m02-field-seal-1", metadata_sha256: sha(metadata), geometry_sha256: sha(geometry),
    evidence: hashes, plan_sha256: "a".repeat(64), development_rows: development,
    outer_rows: Array.from({ length: 20 }, (_, i) => i + 120), embargo_rows: Array.from({ length: 11 }, (_, i) => i + 140),
    folds: [0, 1, 2].map(fold => ({ fold, fit_rows: development.filter(i => Math.floor(i / 40) !== fold),
      validation_rows: development.filter(i => Math.floor(i / 40) === fold), buffer_rows: [] })) };
  const nativeSeal = JSON.stringify({ ...body, seal_sha256: sha(JSON.stringify(body)) });
  return { metadata: file("metadata.json", metadata), geometry: file("geometry.csv", geometry),
    seal: file("seal.json", nativeSeal), evidence, acquisition: file("acquisition.csv", acquisition) };
}

describe("M02 browser custody inspection", () => {
  it("links geometry and folds without decoding gravity", async () => {
    const c = control(), view = await inspectM02FieldSeal(c.metadata, c.geometry, c.seal, c.evidence);
    expect(view.stations).toHaveLength(151);
    expect(view.stations[40].validationFold).toBe(1);
    expect(view.stations[120].partition).toBe("outer");
    expect(view.stations[140].partition).toBe("embargo");
    await expect(checkM02Acquisition(c.acquisition, view)).resolves.toBeUndefined();
    await expect(checkM02Acquisition(file("other.csv", "changed"), view)).rejects.toThrow("Acquisition differs");
  });
  it("rejects missing evidence and changed geometry before acquisition", async () => {
    const c = control();
    await expect(inspectM02FieldSeal(c.metadata, c.geometry, c.seal, c.evidence.slice(1))).rejects.toThrow("missing evidence");
    await expect(inspectM02FieldSeal(c.metadata, file("geometry.csv", "changed"), c.seal, c.evidence)).rejects.toThrow("Seal does not match");
  });
  it("rejects conditional uncertainty and requires the bound covariance bytes", async () => {
    const c = control();
    const metadata = JSON.parse(new TextDecoder().decode(await c.metadata.arrayBuffer()));
    metadata.noise.basis = "explicit_conditional_gaussian";
    await expect(inspectM02FieldSeal(file("metadata.json", JSON.stringify(metadata)), c.geometry, c.seal, c.evidence))
      .rejects.toThrow("uncertainty is ineligible");
    const view = await inspectM02FieldSeal(c.metadata, c.geometry, c.seal, c.evidence);
    const covariance = file("covariance.json", "Authored covariance bytes");
    const bound = { ...view, covarianceSha256: sha(await covariance.arrayBuffer()) };
    await expect(checkM02Acquisition(c.acquisition, bound)).rejects.toThrow("exact covariance");
    await expect(checkM02Acquisition(c.acquisition, bound, covariance)).resolves.toBeUndefined();
    await expect(checkM02Acquisition(c.acquisition, view, covariance)).rejects.toThrow("must not include");
  });
  it.skipIf(!process.env.GEOPHYSICS_M02_BROWSER_CONTROL)("reads a native CLI seal", async () => {
    const root = process.env.GEOPHYSICS_M02_BROWSER_CONTROL!;
    const disk = (path: string): LocalFile => {
      const b = readFileSync(path);
      return file(path.split(/[\\/]/).at(-1)!, b.toString("utf8"));
    };
    const evidence = JSON.parse(readFileSync(join(root, "metadata.json"), "utf8")).evidence as Record<string, string>;
    const records = Object.values(evidence).map(h => disk(join(root, "evidence", h + ".json")));
    const attachmentNames = new Set<string>();
    for (const h of Object.values(evidence)) {
      const record = JSON.parse(readFileSync(join(root, "evidence", h + ".json"), "utf8"));
      Object.values(record.attachments as Record<string, string>).forEach(v => attachmentNames.add(v));
    }
    const attachments = [...attachmentNames].map(h => disk(join(root, "evidence", h + ".bin")));
    const view = await inspectM02FieldSeal(disk(join(root, "metadata.json")), disk(join(root, "geometry.csv")),
      disk(join(root, "seal.json")), [...records, ...attachments]);
    expect(view.stations.length).toBeGreaterThan(50);
  });
});
