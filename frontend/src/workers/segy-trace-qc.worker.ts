import { parseSegyTraceQc, SEGY_MAX_BYTES, type SegyDeclaration } from "../api/segy-trace-qc";

self.onmessage = async (event: MessageEvent<{ file: File; declaration: SegyDeclaration }>) => {
  try {
    const { file, declaration } = event.data;
    if (file.size <= 3600 || file.size > SEGY_MAX_BYTES) throw new Error("Size");
    const buffer = await file.arrayBuffer();
    const digest = await crypto.subtle.digest("SHA-256", buffer);
    const hash = Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, "0")).join("");
    const qc = parseSegyTraceQc(buffer, declaration, hash);
    self.postMessage({ ok: true, qc, buffer }, { transfer: [buffer] });
  } catch {
    self.postMessage({ ok: false });
  }
};
