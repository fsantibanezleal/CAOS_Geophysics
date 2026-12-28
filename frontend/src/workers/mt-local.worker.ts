/// <reference types="vite/client" />
import edi from "../../../data-pipeline/edi_preflight.py?raw";
import electromagnetics from "../../../data-pipeline/electromagnetics.py?raw";
import geology from "../../../data-pipeline/geology.py?raw";
import inverse from "../../../data-pipeline/mt_local_inverse.py?raw";

interface Runtime {
  FS: { writeFile(path: string, bytes: Uint8Array): void };
  loadPackage(names: string[]): Promise<void>;
  runPythonAsync<T>(source: string): Promise<T>;
}

self.onmessage = async ({ data }: MessageEvent<{ bytes: ArrayBuffer; options: object; parameters?: object }>) => {
  try {
    if (!(data.bytes instanceof ArrayBuffer) || data.bytes.byteLength < 128 || data.bytes.byteLength > 5 * 1024 * 1024)
      throw new Error("Select an original EDI from 128 bytes to 5 MiB.");
    const base = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";
    const url = base + "pyodide.mjs";
    const module = await import(/* @vite-ignore */ url) as { loadPyodide(o: { indexURL: string }): Promise<Runtime> };
    const runtime = await module.loadPyodide({ indexURL: base });
    await runtime.loadPackage(["numpy", "scipy"]);
    const encode = (s: string) => new TextEncoder().encode(s);
    for (const [name, source] of [["edi_preflight", edi], ["electromagnetics", electromagnetics], ["geology", geology], ["mt_local_inverse", inverse]])
      runtime.FS.writeFile("/" + name + ".py", encode(source));
    runtime.FS.writeFile("/source.edi", new Uint8Array(data.bytes));
    runtime.FS.writeFile("/options.json", encode(JSON.stringify({ options: data.options, parameters: data.parameters })));
    const encoded = await runtime.runPythonAsync<string>(`
import sys, json
sys.path.insert(0, "/")
from edi_preflight import preview_edi
with open("/options.json", encoding="utf-8") as f:
    config = json.load(f)
if "parameters" in config:
    from mt_local_inverse import preview_inverse
    result = preview_inverse("/source.edi", config["options"], config["parameters"])
else:
    result = preview_edi("/source.edi", **config["options"])
json.dumps(result, allow_nan=False)
`);
    const result = JSON.parse(encoded);
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", data.bytes));
    const digest = Array.from(hash, n => n.toString(16).padStart(2, "0")).join("");
    const screen = data.parameters ? result.screen : result;
    if (result.schema !== (data.parameters ? "caos/edi-preliminary-inverse/v1" : "caos/edi-preflight-preview/v1") ||
        screen?.provenance?.source_sha256 !== digest ||
        screen?.provenance?.official_parser_verified !== false ||
        screen?.one_d_inversion_eligible !== false)
      throw new Error("EDI preview failed original-byte identity verification.");
    const sourceHashes: Record<string, string> = {};
    for (const [name, source] of [["edi_preflight", edi], ["electromagnetics", electromagnetics],
      ["geology", geology], ["mt_local_inverse", inverse]]) {
      const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", encode(source)));
      sourceHashes[name] = Array.from(hash, n => n.toString(16).padStart(2, "0")).join("");
    }
    result.browser_execution = { runtime: "pyodide-0.29.5", source_sha256: sourceHashes,
      lane: "browser-local-preliminary", original_sha256: digest };
    self.postMessage({ ok: true, result });
  } catch (error) {
    self.postMessage({ ok: false, error: error instanceof Error ? error.message : String(error) });
  }
};
