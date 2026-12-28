/// <reference types="vite/client" />
import edi from "../../../data-pipeline/edi.py?raw";
import electromagnetics from "../../../data-pipeline/electromagnetics.py?raw";
import geology from "../../../data-pipeline/geology.py?raw";

interface Runtime {
  FS: { writeFile(path: string, bytes: Uint8Array): void };
  loadPackage(names: string[]): Promise<void>;
  runPythonAsync<T>(source: string): Promise<T>;
}

self.onmessage = async ({ data }: MessageEvent<{ bytes: ArrayBuffer; options: object }>) => {
  try {
    if (!(data.bytes instanceof ArrayBuffer) || data.bytes.byteLength < 128 || data.bytes.byteLength > 5 * 1024 * 1024)
      throw new Error("Select an original EDI from 128 bytes to 5 MiB.");
    const base = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";
    const url = base + "pyodide.mjs";
    const module = await import(/* @vite-ignore */ url) as { loadPyodide(o: { indexURL: string }): Promise<Runtime> };
    const runtime = await module.loadPyodide({ indexURL: base });
    await runtime.loadPackage(["numpy", "scipy"]);
    const encode = (s: string) => new TextEncoder().encode(s);
    for (const [name, source] of [["edi", edi], ["electromagnetics", electromagnetics], ["geology", geology]])
      runtime.FS.writeFile("/" + name + ".py", encode(source));
    runtime.FS.writeFile("/source.edi", new Uint8Array(data.bytes));
    runtime.FS.writeFile("/options.json", encode(JSON.stringify(data.options)));
    const encoded = await runtime.runPythonAsync<string>(`
import sys, json
sys.path.insert(0, "/")
from edi import preview_edi
with open("/options.json", encoding="utf-8") as f:
    options = json.load(f)
json.dumps(preview_edi("/source.edi", **options), allow_nan=False)
`);
    const result = JSON.parse(encoded);
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", data.bytes));
    const digest = Array.from(hash, n => n.toString(16).padStart(2, "0")).join("");
    if (result.schema !== "caos/edi-preflight-preview/v1" ||
        result.provenance?.source_sha256 !== digest ||
        result.provenance?.official_parser_verified !== false ||
        result.one_d_inversion_eligible !== false)
      throw new Error("EDI preview failed original-byte identity verification.");
    self.postMessage({ ok: true, result });
  } catch (error) {
    self.postMessage({ ok: false, error: error instanceof Error ? error.message : String(error) });
  }
};
