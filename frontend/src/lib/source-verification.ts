export const BROWSER_SOURCE_LIMIT = 16 * 1024 * 1024;

export type PinnedSource = { expected_bytes?: number | null; sha256?: string | null };
export type SourceVerification = "verified" | "size_mismatch" | "hash_mismatch" | "unsupported";

/** Check a user-selected local original. No network request or upload is made. */
export async function verifyLocalSource(file: File, source: PinnedSource): Promise<SourceVerification> {
  if (!Number.isSafeInteger(source.expected_bytes) || !source.sha256 ||
      !/^[0-9a-f]{64}$/i.test(source.sha256) || file.size > BROWSER_SOURCE_LIMIT) return "unsupported";
  if (file.size !== source.expected_bytes) return "size_mismatch";
  const bytes = await file.arrayBuffer();
  if (bytes.byteLength !== file.size) return "size_mismatch";
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const hash = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join("");
  return hash === source.sha256.toLowerCase() ? "verified" : "hash_mismatch";
}
