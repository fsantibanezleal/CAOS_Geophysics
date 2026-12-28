import { useEffect, useRef, useState } from "react";
import { browserDownloadTarget, downloadVerifiedSource, type DownloadSource } from "../lib/source-download";

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
}

export function VerifiedSourceDownload({ source, spanish }: { source: DownloadSource; spanish: boolean }) {
  const [state, setState] = useState<"idle" | "loading" | "verified" | "failed">("idle");
  const [receipt, setReceipt] = useState<Awaited<ReturnType<typeof downloadVerifiedSource>>["receipt"] | null>(null);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => { active.current?.abort(); active.current = null; }, []);
  if (!browserDownloadTarget(source)) return null;
  async function download() {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    const timeout = setTimeout(() => controller.abort(), 30_000);
    setState("loading"); setReceipt(null);
    try {
      const result = await downloadVerifiedSource(source, controller.signal);
      if (active.current !== controller || controller.signal.aborted) return;
      saveBlob(result.blob, result.filename);
      setReceipt(result.receipt); setState("verified");
    } catch {
      if (active.current === controller) setState("failed");
    } finally {
      clearTimeout(timeout);
      if (active.current === controller) active.current = null;
    }
  }
  return <div>
    <button className="btn" type="button" disabled={state === "loading"} onClick={download}>
      {spanish ? "Descargar fuente verificada" : "Download verified source"}
    </button>
    <p role="status">{state === "loading" ? (spanish ? "Verificando fuente…" : "Verifying source…")
      : state === "verified" ? (spanish ? "Tamaño y SHA-256 verificados." : "Size and SHA-256 verified.")
      : state === "failed" ? (spanish ? "Descarga o verificación fallida. Use el enlace del proveedor."
        : "Download or verification failed. Use the provider link.") : ""}</p>
    {receipt && <button className="btn" type="button" onClick={() => saveBlob(
      new Blob([JSON.stringify(receipt, null, 2)], { type: "application/json" }), `${receipt.source_id}-receipt.json`)}>
      {spanish ? "Guardar recibo de procedencia" : "Save provenance receipt"}
    </button>}
  </div>;
}
