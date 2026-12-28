import { createHash } from "node:crypto";
import { readFileSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { gunzipSync } from "node:zlib";
import { describe, expect, it } from "vitest";
import artifactIndex from "../data/frenchman-flat-profile-index.json";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const bundle = join(repo, "data/derived/field/frenchman-flat");
const sha = (bytes: Uint8Array) => createHash("sha256").update(bytes).digest("hex");

describe("Frenchman Flat published profile artifacts", () => {
  it("pins the source-bound manifest and display-only overview", () => {
    const manifestPath = join(bundle, artifactIndex.manifest.path);
    const manifestBytes = readFileSync(manifestPath);
    expect(manifestBytes.byteLength).toBe(artifactIndex.manifest.bytes);
    expect(sha(manifestBytes)).toBe(artifactIndex.manifest.sha256);
    const overviewBytes = readFileSync(join(bundle, artifactIndex.overview.path));
    expect(overviewBytes.byteLength).toBe(artifactIndex.overview.bytes);
    expect(sha(overviewBytes)).toBe(artifactIndex.overview.sha256);
    const manifest = JSON.parse(manifestBytes.toString("utf8"));
    const overview = JSON.parse(overviewBytes.toString("utf8"));
    expect(manifest.source_sha256).toBe(artifactIndex.source_sha256);
    expect(manifest.records).toBe(artifactIndex.records);
    expect(manifest.profile_count).toBe(artifactIndex.profile_count);
    expect(overview.source_sha256).toBe(artifactIndex.source_sha256);
    expect(overview.display_decimation).toMatch(/preview samples only/i);
  });

  it("hashes and accounts for every full-resolution profile row", () => {
    const manifest = JSON.parse(readFileSync(join(bundle, artifactIndex.manifest.path), "utf8"));
    let totalBytes = 0, totalRows = 0;
    expect(manifest.profiles).toHaveLength(artifactIndex.profile_count);
    for (const profile of manifest.profiles as Array<{ line_id: string; path: string; bytes: number; sha256: string; records: number }>) {
      const path = join(bundle, profile.path);
      expect(statSync(path).size, `${profile.line_id} bytes`).toBe(profile.bytes);
      const compressed = readFileSync(path);
      expect(sha(compressed), `${profile.line_id} SHA-256`).toBe(profile.sha256);
      const csv = gunzipSync(compressed);
      let rowCount = 0, lineStart = 0, previousSourceLine = 0;
      for (let offset = 0; offset <= csv.length; offset++) {
        if (offset === csv.length && lineStart === csv.length) break;
        if (offset !== csv.length && csv[offset] !== 10) continue;
        if (rowCount > 0) {
          const comma = csv.indexOf(44, lineStart);
          expect(comma, `${profile.line_id} CSV identity field`).toBeGreaterThan(lineStart);
          const sourceLine = Number(csv.subarray(lineStart, comma).toString("ascii"));
          expect(Number.isSafeInteger(sourceLine) && sourceLine > previousSourceLine, `${profile.line_id} ordered source row`).toBe(true);
          const nextComma = csv.indexOf(44, comma + 1);
          expect(csv.subarray(comma + 1, nextComma).toString("ascii")).toBe(profile.line_id);
          previousSourceLine = sourceLine;
        }
        rowCount++;
        lineStart = offset + 1;
      }
      expect(rowCount - 1, `${profile.line_id} observations`).toBe(profile.records);
      totalBytes += compressed.byteLength;
      totalRows += rowCount - 1;
    }
    expect(totalBytes).toBe(artifactIndex.profile_payload_bytes);
    expect(totalBytes).toBeLessThanOrEqual(artifactIndex.maximum_profile_payload_bytes);
    expect(totalRows).toBe(artifactIndex.records);
  }, 60_000);
});
