export interface MtLocalOptions {
  units: "ohm" | "mt";
  sign_convention: "+" | "-";
  variance_convention: "complex" | "per-real-component";
  rotation: "preserve" | "geographic";
  rotation_reference: "geographic-north" | null;
}

/** Preliminary strict raw-block screen, entirely within a disposable browser worker.
 * Official parser agreement and the authenticated M05 receipt remain separate.
 */
export async function runMtLocal(file: File, options: MtLocalOptions, signal?: AbortSignal): Promise<unknown> {
  if (!(file instanceof File) || file.size < 128 || file.size > 5 * 1024 * 1024)
    throw new Error("Select an original EDI from 128 bytes to 5 MiB.");
  if (signal?.aborted) throw new DOMException("EDI preview cancelled.", "AbortError");
  const bytes = await file.arrayBuffer();
  if (signal?.aborted) throw new DOMException("EDI preview cancelled.", "AbortError");
  const worker = new Worker(new URL("../workers/mt-local.worker.ts", import.meta.url), { type: "module" });
  return new Promise((resolve, reject) => {
    const finish = () => { clearTimeout(timeout); signal?.removeEventListener("abort", abort); worker.terminate(); };
    const abort = () => { finish(); reject(new DOMException("EDI preview cancelled.", "AbortError")); };
    const timeout = setTimeout(() => { finish(); reject(new Error("EDI preview exceeded 180 seconds.")); }, 180_000);
    worker.onerror = event => { finish(); reject(new Error(event.message || "EDI worker failed.")); };
    signal?.addEventListener("abort", abort, { once: true });
    worker.onmessage = ({ data }: MessageEvent<{ok: boolean; result?: unknown; error?: string}>) => {
      finish();
      if (data.ok) resolve(data.result);
      else reject(new Error(data.error || "EDI preview failed."));
    };
    worker.postMessage({ bytes, options }, [bytes]);
  });
}
