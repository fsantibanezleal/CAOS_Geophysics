import type { MtLocalOptions } from "./mt-local";

export interface MtLocalInverseParameters {
  thickness_m: number[];
  initial_ohm_m: number[];
  beta: number;
  bootstrap_samples: number;
  seed: number;
}

/** Exploratory fixed-thickness inversion. The EDI remains in a disposable worker. */
export async function runMtLocalInverse(file: File, options: MtLocalOptions,
  parameters: MtLocalInverseParameters, signal?: AbortSignal): Promise<unknown> {
  if (!(file instanceof File) || file.size < 128 || file.size > 5 * 1024 * 1024)
    throw new Error("Select an original EDI from 128 bytes to 5 MiB.");
  if (signal?.aborted) throw new DOMException("Cancelled.", "AbortError");
  const bytes = await file.arrayBuffer();
  if (signal?.aborted) throw new DOMException("Cancelled.", "AbortError");
  const worker = new Worker(new URL("../workers/mt-local.worker.ts", import.meta.url), { type: "module" });
  return new Promise((resolve, reject) => {
    const finish = () => { clearTimeout(timeout); signal?.removeEventListener("abort", abort); worker.terminate(); };
    const abort = () => { finish(); reject(new DOMException("Cancelled.", "AbortError")); };
    const timeout = setTimeout(() => { finish(); reject(new Error("EDI inversion exceeded 180 seconds.")); }, 180_000);
    signal?.addEventListener("abort", abort, { once: true });
    worker.onerror = event => { finish(); reject(new Error(event.message || "EDI worker failed.")); };
    worker.onmessage = ({ data }: MessageEvent<{ok: boolean; result?: unknown; error?: string}>) => {
      finish();
      if (data.ok) resolve(data.result);
      else reject(new Error(data.error || "EDI inversion failed."));
    };
    worker.postMessage({ bytes, options, parameters }, [bytes]);
  });
}
