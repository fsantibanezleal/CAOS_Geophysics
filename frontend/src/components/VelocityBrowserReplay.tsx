import { useEffect, useRef, useState } from "react";
import { readBrowserVelocityReplay, verifyBrowserVelocityReplay } from "../api/velocity-browser-replay";
import type { BrowserVelocityResult } from "../api/velocity-browser";

/** Recompute an exported local result, including any pinned optional inference. */
export function VelocityBrowserReplay({ es }: { es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [file, setFile] = useState<File | null>(null);
  const [state, setState] = useState<"idle" | "running" | "verified" | "failed">("idle");
  const [detail, setDetail] = useState("");
  const worker = useRef<Worker | null>(null);
  useEffect(() => () => worker.current?.terminate(), []);
  async function replay() {
    if (!file || file.size > 8 * 1048576) { setState("failed"); return; }
    setState("running"); setDetail("");
    try {
      const parsed = readBrowserVelocityReplay(new Uint8Array(await file.arrayBuffer()));
      const bytes = new TextEncoder().encode(JSON.stringify(parsed.request));
      const digest = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(v => v.toString(16).padStart(2, "0")).join("");
      if (digest !== parsed.provenance.effective_request_sha256 || bytes.byteLength !== parsed.provenance.effective_request_bytes) throw new Error();
      worker.current?.terminate();
      const job = new Worker(new URL("../workers/velocity-browser.worker.ts", import.meta.url), { type: "module" });
      worker.current = job;
      const finish = () => { job.terminate(); worker.current = null; };
      job.onmessage = (event: MessageEvent<{ ok: boolean; result?: BrowserVelocityResult }>) => {
        try {
          if (!event.data.ok || !event.data.result) throw new Error();
          verifyBrowserVelocityReplay(parsed.expected, event.data.result);
          setDetail(`${parsed.provenance.source_filename} · ${digest}`); setState("verified");
        } catch { setState("failed"); } finally { finish(); }
      };
      job.onerror = () => { setState("failed"); finish(); };
      job.postMessage({ sourceBytes: bytes.buffer, lambda: parsed.request.lambda, includeM12: parsed.includeM12,
        includeV31: parsed.includeV31, includeTradeoff: parsed.includeTradeoff, targetCell: parsed.targetCell }, [bytes.buffer]);
    } catch { setState("failed"); }
  }
  return <details className="processing-provenance"><summary>{t("Verify a browser result export", "Verificar una exportación del navegador")}</summary>
    <p>{t("Recompute the exported request and compare every numerical field and model identity. The original source-file hash is a declaration unless the original file is also available.", "Recalcule la solicitud exportada y compare todos los campos numéricos e identidades. El hash del archivo original es una declaración si no se dispone de ese archivo.")}</p>
    <label className="select-control"><span>{t("Browser result JSON", "Resultado JSON del navegador")}</span><input type="file" accept=".json,application/json" disabled={state === "running"} onChange={e => { setFile(e.target.files?.[0] ?? null); setState("idle"); setDetail(""); }} /></label>
    <button className="btn" disabled={!file || state === "running"} onClick={() => void replay()}>{t("Replay and verify", "Reproducir y verificar")}</button>
    <p role="status">{state === "running" ? t("Recomputing locally…", "Recalculando localmente…") : state === "verified" ? t("Numerical replay matches", "La reproducción numérica coincide") : state === "failed" ? t("Replay rejected or differs from the export", "Reproducción rechazada o distinta de la exportación") : ""} {detail}</p>
  </details>;
}
