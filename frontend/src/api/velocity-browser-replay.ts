import { parseVelocityRequest, type BrowserVelocityResult } from "./velocity-browser";
import { strictVelocityJson } from "./velocity-local-contracts";

type Provenance = { source_filename: string; source_file_sha256: string; source_file_bytes: number;
  effective_request_sha256: string; effective_request_bytes: number };
export type BrowserVelocityReplay = { result: BrowserVelocityResult; provenance: Provenance };

const invalid = (): never => { throw new Error("Browser velocity export is invalid or differs from its replay"); };
const object = (v: unknown): Record<string, unknown> => {
  if (!v || typeof v !== "object" || Array.isArray(v)) return invalid();
  return v as Record<string, unknown>;
};

/** Admit the envelope only. Its numerical content must subsequently be replayed. */
export function readBrowserVelocityReplay(bytes: Uint8Array) {
  const data = object(strictVelocityJson(bytes, 600000, 8 * 1048576, 16));
  const { provenance: raw, ...result } = data;
  const p = object(raw);
  const keys = ["source_filename", "source_file_sha256", "source_file_bytes", "effective_request_sha256", "effective_request_bytes"];
  if (Object.keys(p).length !== keys.length || !keys.every(k => Object.hasOwn(p, k)) ||
      typeof p.source_filename !== "string" || !p.source_filename.length || p.source_filename.length > 255 ||
      ![p.source_file_sha256, p.effective_request_sha256].every(v => typeof v === "string" && /^[a-f0-9]{64}$/.test(v)) ||
      ![p.source_file_bytes, p.effective_request_bytes].every(v => typeof v === "number" && Number.isSafeInteger(v) && v > 0 && v <= 512 * 1024) ||
      result.schema !== "geophysics.velocity-browser-result/v2") return invalid();
  const request = parseVelocityRequest(new TextEncoder().encode(JSON.stringify(result.request)));
  const spread = result.point_spread === undefined ? undefined : object(result.point_spread);
  const target = spread?.target_cell;
  if (target !== undefined && (typeof target !== "number" || !Number.isInteger(target) || target < 0 || target > 255)) return invalid();
  return { expected: result, request, provenance: p as Provenance, includeM12: result.learned !== undefined,
    includeV31: result.residual_v31 !== undefined, includeTradeoff: result.tradeoff !== undefined, targetCell: target as number | undefined };
}

/** Check every field, including physical arrays, identities and claims, against a
 * fresh computation. Numeric tolerance accommodates serialized float rounding. */
export function verifyBrowserVelocityReplay(expected: Record<string, unknown>, actual: BrowserVelocityResult) {
  function compare(a: unknown, b: unknown): void {
    if (typeof a === "number" && typeof b === "number") {
      if (!Number.isFinite(a) || !Number.isFinite(b) || Math.abs(a - b) > 1e-10 * Math.max(1, Math.abs(b))) invalid();
    } else if (Array.isArray(a) && Array.isArray(b)) {
      if (a.length !== b.length) invalid();
      a.forEach((v, i) => compare(v, b[i]));
    } else if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a) && !Array.isArray(b)) {
      const x = object(a), y = object(b), keys = Object.keys(y);
      if (Object.keys(x).length !== keys.length || !keys.every(k => Object.hasOwn(x, k))) invalid();
      keys.forEach(k => compare(x[k], y[k]));
    } else if (a !== b) invalid();
  }
  compare(expected, actual);
}
