import { unzipSync } from "fflate";
import { ApiClient } from "./client";
import { PHYSICAL_CORRECTION, PHYSICAL_TRANSFORM, hash, integer, keys, processingId, processingObject, same, sha, type PhysicalJob } from "./processing-contracts";

const M = 1048576;
const MAX = 128 * M + 65536;
const schema = "geophysics.physical-lineage-export/v1";
const member = (kind: string, index: number) => `${kind}/${String(index).padStart(4, "0")}.json`;
const decode = (bytes: Uint8Array) => processingObject(JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)), "lineage member");

/** Verify the server's exact stored bytes against the selected authenticated job. */
export async function verifyPhysicalLineage(bytes: Uint8Array, job: PhysicalJob, ownerId: string): Promise<void> {
  if (job.state !== "succeeded" || !job.result_sha256 || bytes.length < 22 || bytes.length > MAX) throw new Error("Invalid lineage export state or size");
  same(job.request.owner_id, ownerId, "lineage owner");
  const names = new Set<string>();
  const allowed = new Set(["manifest.json", ...Array.from({ length: 5 }, (_, i) => member("datasets", i)),
    ...Array.from({ length: 4 }, (_, i) => i + 1).flatMap(i => [member("requests", i), member("results", i)])]);
  let total = 0;
  const members = unzipSync(bytes, { filter: file => {
    total += file.originalSize;
    if (!allowed.has(file.name) || names.has(file.name) || file.compression !== 0 ||
        file.size !== file.originalSize || total > 128 * M) throw new Error("Invalid lineage archive member");
    names.add(file.name); return true;
  } });
  if (!members["manifest.json"] || members["manifest.json"].length > 65536) throw new Error("Missing or oversized lineage manifest");
  const manifest = decode(members["manifest.json"]);
  keys(manifest, ["schema", "owner_id", "project_id", "raw_asset_id", "raw_sha256", "raw_bytes",
    "selected_dataset_id", "nodes", "edges", "members", "raw_bytes_included"], "lineage manifest");
  same(manifest.schema, schema, "lineage schema"); same(manifest.raw_bytes_included, false, "raw exclusion");
  same(manifest.owner_id, ownerId, "lineage owner"); same(manifest.project_id, job.project_id, "lineage project");
  for (const k of ["raw_asset_id", "raw_sha256", "raw_bytes"] as const) same(manifest[k], job.request[k], k);
  const nodes = manifest.nodes, edges = manifest.edges;
  if (!Array.isArray(nodes) || nodes.length < 2 || nodes.length > 5 || !Array.isArray(edges) || edges.length !== nodes.length - 1)
    throw new Error("Invalid lineage depth");
  const records = processingObject(manifest.members, "lineage members");
  const expected = ["manifest.json", ...nodes.map((_, i) => member("datasets", i)),
    ...nodes.slice(1).flatMap((_, j) => [member("requests", j + 1), member("results", j + 1)])];
  if (names.size !== expected.length || expected.some(name => !names.has(name))) throw new Error("Incomplete lineage archive");
  keys(records, expected.filter(name => name !== "manifest.json"), "lineage hashes");
  const digests: Record<string, string> = {};
  for (const name of expected.slice(1)) {
    const record = processingObject(records[name], "lineage hash");
    keys(record, ["bytes", "sha256"], "lineage hash"); hash(record.sha256);
    const actual = await sha(members[name]);
    same(record.bytes, members[name].length, "lineage member size"); same(record.sha256, actual, "lineage member hash");
    digests[name] = actual;
  }
  const datasets = nodes.map((_, i) => decode(members[member("datasets", i)]));
  const seen = new Set<string>();
  for (let i = 0; i < nodes.length; i++) {
    const node = processingObject(nodes[i], "lineage node"), dataset = datasets[i], name = member("datasets", i);
    keys(node, ["dataset_id", "version", "sha256", "bytes"], "lineage node");
    const id = processingId(dataset.dataset_id); integer(dataset.version, 1);
    if (seen.has(id)) throw new Error("Duplicate lineage dataset"); seen.add(id);
    same(node.dataset_id, id, "node identity"); same(node.version, dataset.version, "node version");
    same(node.sha256, digests[name], "node hash"); same(node.bytes, members[name].length, "node size");
    same(dataset.schema, "geophysics.physical-dataset/v2", "dataset schema");
    for (const k of ["owner_id", "project_id", "raw_asset_id", "raw_sha256", "raw_bytes"] as const)
      same(dataset[k], manifest[k], k);
    same(dataset.root_dataset_id, datasets[0].dataset_id, "root identity");
    if (!i) {
      same(dataset.kind, "root", "root kind"); same(dataset.parent_dataset_id, null, "root parent");
      same(dataset.parent_dataset_sha256, null, "root parent hash"); continue;
    }
    const parent = datasets[i-1], edge = processingObject(edges[i-1], "lineage edge");
    const reqName = member("requests", i), resultName = member("results", i);
    const req = decode(members[reqName]), result = decode(members[resultName]);
    keys(edge, ["parent_dataset_id", "child_dataset_id", "job_id", "method_id"], "lineage edge");
    same(dataset.kind, "derived", "child kind"); same(dataset.parent_dataset_id, parent.dataset_id, "parent identity");
    same(dataset.parent_dataset_sha256, digests[member("datasets", i-1)], "parent hash");
    same(edge.parent_dataset_id, parent.dataset_id, "edge parent"); same(edge.child_dataset_id, id, "edge child");
    same(req.schema, "geophysics.physical-request/v2", "request schema"); same(result.schema, "geophysics.physical-result/v2", "result schema");
    processingId(req.job_id);
    if (![PHYSICAL_CORRECTION, PHYSICAL_TRANSFORM].includes(req.method_id as typeof PHYSICAL_CORRECTION)) throw new Error("Unsupported lineage method");
    for (const k of ["job_id", "method_id"] as const) { same(req[k], edge[k], k); same(result[k], req[k], k); }
    for (const k of ["owner_id", "project_id", "raw_asset_id", "raw_sha256", "raw_bytes"] as const) {
      same(req[k], manifest[k], k); same(result[k], manifest[k], k);
    }
    same(req.root_dataset_id, datasets[0].dataset_id, "request root");
    same(req.dataset_id, parent.dataset_id, "request parent"); same(result.dataset_id, parent.dataset_id, "result parent");
    same(req.dataset_sha256, digests[member("datasets", i-1)], "request parent hash");
    same(result.dataset_sha256, req.dataset_sha256, "result parent hash");
    same(result.request_sha256, digests[reqName], "result request hash");
    same(result.output_dataset_id, id, "result child"); same(result.output_dataset_sha256, digests[name], "result child hash");
    const production = processingObject(dataset.production, "production");
    same(production.job_id, req.job_id, "production job"); same(production.method_id, req.method_id, "production method");
    same(production.request_sha256, digests[reqName], "production request hash");
    same(production.scientific_verdict, result.scientific_verdict, "production verdict");
    if (i > 1) {
      const prior = processingObject(req.parent_production, "prior production");
      same(prior.output_dataset_id, parent.dataset_id, "prior child");
      same(prior.output_dataset_sha256, digests[member("datasets", i-1)], "prior child hash");
      same(prior.job_id, processingObject(edges[i-2], "prior edge").job_id, "prior job");
      same(prior.request_sha256, digests[member("requests", i-1)], "prior request hash");
      same(prior.result_sha256, digests[member("results", i-1)], "prior result hash");
    } else same(req.parent_production, null, "root production");
    if (i === nodes.length-1) {
      same(manifest.selected_dataset_id, id, "selected child");
      same(req.job_id, job.job_id, "selected job"); same(req.method_id, job.method_id, "selected method");
      same(req.dataset_id, job.dataset_id, "selected parent"); same(req.dataset_sha256, job.dataset_sha256, "selected parent hash");
      same(digests[reqName], job.request_sha256, "selected request hash"); same(digests[resultName], job.result_sha256, "selected result hash");
    }
  }
}

export async function fetchPhysicalLineage(api: ApiClient, projectId: string, job: PhysicalJob, ownerId: string, signal: AbortSignal) {
  processingId(projectId); processingId(job.job_id);
  same(job.project_id, projectId, "project"); same(job.request.owner_id, ownerId, "owner");
  if (job.state !== "succeeded") throw new Error("Physical job is not ready");
  const bytes = await api.requestBoundedBytes(`/api/projects/${projectId}/jobs/${job.job_id}/export/lineage`, MAX, { signal });
  await verifyPhysicalLineage(bytes, job, ownerId);
  signal.throwIfAborted();
  return new Blob([bytes.slice().buffer], { type: "application/zip" });
}
