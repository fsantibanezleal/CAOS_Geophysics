import { MAX_BYTES, MIN_BYTES } from "./mt-preflight-display";

export async function hashSelectedEdi(file: File, signal: AbortSignal): Promise<string> {
  if (file.size < MIN_BYTES || file.size > MAX_BYTES) throw new Error("Invalid EDI size.");
  signal.throwIfAborted();
  const bytes = await file.arrayBuffer();
  signal.throwIfAborted();
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  signal.throwIfAborted();
  return Array.from(new Uint8Array(digest), v => v.toString(16).padStart(2, "0")).join("");
}
