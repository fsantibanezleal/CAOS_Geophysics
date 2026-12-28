import { describe, expect, it } from "vitest";
import { calculateVelocityInBrowser, type VelocityRequest } from "../api/velocity-browser";
import { readBrowserVelocityReplay, verifyBrowserVelocityReplay } from "../api/velocity-browser-replay";

const request: VelocityRequest = { schema: "geophysics.velocity-user-data/v1", id: "replay", source: { citation: "Control", rights: "CC0", scope: "synthetic-control" },
  frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" }, lambda: 100,
  ray_ids: Array.from({ length: 8 }, (_, i) => `r${i}`), rays_m: Array.from({ length: 8 }, (_, i) => [0, i*50, 800, i*50]),
  times_s: Array(8).fill(.39), sigma_s: Array(8).fill(.001) };
const encode = (v: unknown) => new TextEncoder().encode(JSON.stringify(v));

describe("browser result replay", () => {
  it("adversarial: replays all numerical fields and rejects changes to the model or claims", () => {
    const result = calculateVelocityInBrowser(request, 7);
    const provenance = { source_filename: "input.json", source_file_sha256: "a".repeat(64), source_file_bytes: 123,
      effective_request_sha256: "b".repeat(64), effective_request_bytes: 123 };
    const parsed = readBrowserVelocityReplay(encode({ ...result, provenance }));
    expect(parsed.targetCell).toBe(7);
    verifyBrowserVelocityReplay(parsed.expected, calculateVelocityInBrowser(parsed.request, parsed.targetCell));
    const altered = structuredClone(result); altered.velocity_m_s[0][0] += 1;
    expect(() => verifyBrowserVelocityReplay(parsed.expected, altered)).toThrow();
    expect(() => readBrowserVelocityReplay(encode({ ...result, provenance: { ...provenance, effective_request_sha256: "invalid" } }))).toThrow();
  });
});
