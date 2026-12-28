import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { zipSync } from "fflate";
import { describe, expect, it, vi } from "vitest";
import { ApiClient } from "../api/client";
import { fetchPhysicalLineage, verifyPhysicalLineage } from "../api/physical-lineage";
import { PHYSICAL_CORRECTION, parseProjectProcessingJob, sha, type PhysicalJob } from "../api/processing-contracts";
import { PhysicalLineageExport } from "../components/PhysicalLineageExport";

const id = (n: number) => `00000000-0000-0000-0000-${String(n).padStart(12, "0")}`;
const encode = (v: unknown) => new TextEncoder().encode(JSON.stringify(v));
async function fixture() {
  const family = { owner_id: id(1), project_id: id(2), raw_asset_id: id(3), raw_sha256: "a".repeat(64), raw_bytes: 100 };
  const root = encode({ schema: "geophysics.physical-dataset/v2", ...family, dataset_id: id(4), root_dataset_id: id(4),
    version: 1, kind: "root", parent_dataset_id: null, parent_dataset_sha256: null });
  const rootHash = await sha(root);
  const request = { schema: "geophysics.physical-request/v2" as const, ...family, job_id: id(5), dataset_id: id(4),
    dataset_sha256: rootHash, root_dataset_id: id(4), method_id: PHYSICAL_CORRECTION, parent_production: null };
  const req = encode(request), reqHash = await sha(req);
  const child = encode({ schema: "geophysics.physical-dataset/v2", ...family, dataset_id: id(6), root_dataset_id: id(4),
    version: 2, kind: "derived", parent_dataset_id: id(4), parent_dataset_sha256: rootHash,
    production: { job_id: id(5), method_id: PHYSICAL_CORRECTION, request_sha256: reqHash, scientific_verdict: "passed" } });
  const result = encode({ schema: "geophysics.physical-result/v2", ...family, job_id: id(5), method_id: PHYSICAL_CORRECTION,
    dataset_id: id(4), dataset_sha256: rootHash, request_sha256: reqHash, output_dataset_id: id(6),
    output_dataset_sha256: await sha(child), scientific_verdict: "passed" });
  const members: Record<string, Uint8Array> = { "datasets/0000.json": root, "datasets/0001.json": child,
    "requests/0001.json": req, "results/0001.json": result };
  const records = Object.fromEntries(await Promise.all(Object.entries(members).map(async ([name, body]) =>
    [name, { bytes: body.length, sha256: await sha(body) }])));
  const manifest = { schema: "geophysics.physical-lineage-export/v1", ...family, selected_dataset_id: id(6),
    raw_bytes_included: false, nodes: [
      { dataset_id: id(4), version: 1, ...records["datasets/0000.json"] },
      { dataset_id: id(6), version: 2, ...records["datasets/0001.json"] }],
    edges: [{ parent_dataset_id: id(4), child_dataset_id: id(6), job_id: id(5), method_id: PHYSICAL_CORRECTION }], members: records };
  members["manifest.json"] = encode(manifest);
  const job = parseProjectProcessingJob({ job_id: id(5), project_id: id(2), dataset_id: id(4), dataset_sha256: rootHash,
    method_id: PHYSICAL_CORRECTION, request, request_sha256: reqHash, result_sha256: await sha(result),
    preflight: { schema: "geophysics.physical-preflight/v1", admission_receipt_sha256: "b".repeat(64),
      stage_bytes: 1, permanent_bytes: 1, fingerprint: "c".repeat(64) }, state: "succeeded", cancel_requested: false,
    created_at: "2026-12-30T00:00:00Z", started_at: "2026-12-30T00:00:01Z", finished_at: "2026-12-30T00:00:02Z",
    wall_ms: 1, peak_rss_bytes: 1, scratch_bytes: 0, error: null, result_url: `/api/projects/${id(2)}/jobs/${id(5)}/result` }) as PhysicalJob;
  return { job, members, manifest };
}

describe("authenticated physical lineage export", () => {
  it("fetches same-origin with cookies and verifies before returning a download", async () => {
    const { job, members } = await fixture(), archive = zipSync(members, { level: 0 });
    const transport = vi.fn(async () => new Response(archive.slice().buffer, { status: 200 }));
    const api = new ApiClient("https://example.org", transport as typeof fetch);
    const blob = await fetchPhysicalLineage(api, id(2), job, id(1), new AbortController().signal);
    expect(blob.size).toBe(archive.length);
    expect(transport).toHaveBeenCalledWith(new URL(`https://example.org/api/projects/${id(2)}/jobs/${id(5)}/export/lineage`),
      expect.objectContaining({ credentials: "same-origin", redirect: "error", cache: "no-store" }));
    await expect(fetchPhysicalLineage(api, id(2), job, id(9), new AbortController().signal)).rejects.toThrow();
    expect(transport).toHaveBeenCalledTimes(1);
  });
  it("rejects changed bytes, a rehashed result, and a foreign owner", async () => {
    const { job, members, manifest } = await fixture();
    await expect(verifyPhysicalLineage(zipSync(members, { level: 0 }), job, id(9))).rejects.toThrow();
    const altered: Record<string, Uint8Array> = { ...members, "results/0001.json": encode({ ...JSON.parse(new TextDecoder().decode(members["results/0001.json"])), scientific_verdict: "changed" }) };
    await expect(verifyPhysicalLineage(zipSync(altered, { level: 0 }), job, id(1))).rejects.toThrow();
    manifest.members["results/0001.json"] = { bytes: altered["results/0001.json"].length, sha256: await sha(altered["results/0001.json"]) };
    altered["manifest.json"] = encode(manifest);
    await expect(verifyPhysicalLineage(zipSync(altered, { level: 0 }), job, id(1))).rejects.toThrow();
  });
  it("renders the protected export controls in both languages", async () => {
    const { job } = await fixture();
    for (const es of [false, true]) {
      const html = renderToStaticMarkup(createElement(PhysicalLineageExport, { projectId: id(2), ownerId: id(1),
        jobs: [job], api: new ApiClient("https://example.org"), es, onError: vi.fn() }));
      expect(html).toContain(es ? "Verificar y descargar ZIP de linaje" : "Verify and download lineage ZIP");
    }
  });
});
