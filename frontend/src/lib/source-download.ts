import bartlettMetadataUrl from "../assets/bartlett-fgdc.xml?url";
import { BROWSER_SOURCE_LIMIT } from "./source-verification";

export type DownloadSource = {
  source_id: string; object_url?: string | null; acquisition: string;
  rights_decision: string; rights_statement: string; citation: string;
  expected_bytes?: number | null; sha256?: string | null;
};

// Only reviewed endpoints with an explicitly approved same-origin metadata asset.
const reviewedEndpoints: Record<string, { url: string; filename: string; asset: string }> = {
  "bartlett-fgdc": {
    url: "https://data.usgs.gov/datacatalog/metadata/USGS.64188a2ed34eb496d1d1d359.xml",
    filename: "bartlett-fgdc.xml",
    asset: bartlettMetadataUrl,
  },
};
const MAX_DOWNLOAD_BYTES = 1024 * 1024;

export function browserDownloadTarget(source: DownloadSource) {
  const target = Object.hasOwn(reviewedEndpoints, source.source_id) ? reviewedEndpoints[source.source_id] : undefined;
  if (!target || source.acquisition !== "fetch" || source.rights_decision !== "mirror" ||
      !source.rights_statement.trim() || !source.citation.trim() || source.object_url !== target.url ||
      !Number.isSafeInteger(source.expected_bytes) || !source.expected_bytes || source.expected_bytes < 1 ||
      source.expected_bytes > Math.min(MAX_DOWNLOAD_BYTES, BROWSER_SOURCE_LIMIT) ||
      !source.sha256 || !/^[0-9a-f]{64}$/.test(source.sha256)) return null;
  return target;
}

/** Fetch only a reviewed endpoint. Never return bytes until size and digest match. */
export async function downloadVerifiedSource(source: DownloadSource, signal: AbortSignal) {
  const target = browserDownloadTarget(source);
  if (!target) throw new Error("Source download is not approved.");
  const size = source.expected_bytes!;
  // USGS currently sends duplicate CORS headers. Serve the unmodified CC0 metadata locally.
  const asset = target.asset;
  const response = await fetch(asset, { signal, mode: "same-origin", credentials: "omit", redirect: "error" });
  const expectedUrl = new URL(asset, globalThis.location?.origin ?? "http://localhost").href;
  if (!response.ok || response.redirected || (response.url && response.url !== expectedUrl) || !response.body)
    throw new Error("Source response is unavailable or redirected.");
  const length = response.headers.get("content-length");
  if (length !== null && (!/^\d+$/.test(length) || Number(length) !== size)) {
    await response.body.cancel();
    throw new Error("Source size mismatch.");
  }
  const reader = response.body.getReader();
  const bytes = new Uint8Array(size);
  let offset = 0;
  try {
    for (;;) {
      signal.throwIfAborted();
      const { done, value } = await reader.read();
      if (done) break;
      if (value.byteLength > size - offset) throw new Error("Source size mismatch.");
      bytes.set(value, offset);
      offset += value.byteLength;
    }
  } catch (error) {
    await reader.cancel().catch(() => {});
    throw error;
  } finally { reader.releaseLock(); }
  if (offset !== size) throw new Error("Source size mismatch.");
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  signal.throwIfAborted();
  const sha256 = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join("");
  if (sha256 !== source.sha256) throw new Error("Source SHA-256 mismatch.");
  return {
    blob: new Blob([bytes], { type: "application/octet-stream" }), filename: target.filename,
    receipt: { schema: "geophysics.browser-source-receipt/v1", source_id: source.source_id,
      object_url: target.url, bytes: size, sha256, rights_decision: source.rights_decision,
      rights_statement: source.rights_statement, citation: source.citation, transformation: "none",
      delivery: "same-origin-verified-cc0-metadata" },
  };
}
