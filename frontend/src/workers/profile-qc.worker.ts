/// <reference types="vite/client" />
import screen from "../../../data-pipeline/profile_qc.py?raw";
import ert from "../../../data-pipeline/ert.py?raw";
import traveltime from "../../../data-pipeline/traveltime.py?raw";
import mesh from "../../../data-pipeline/profile_mesh.py?raw";
import sources from "../../../data-pipeline/sources.py?raw";

interface Runtime {
  FS: { mkdirTree(path: string): void; writeFile(path: string, bytes: Uint8Array): void };
  loadPackage(names: string[]): Promise<void>;
  runPythonAsync<T>(source: string): Promise<T>;
}

const hash = async (bytes: ArrayBuffer | Uint8Array) =>
  Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes instanceof ArrayBuffer ? bytes : new Uint8Array(bytes).buffer)), b => b.toString(16).padStart(2, "0")).join("");

self.onmessage = async ({ data }: MessageEvent<{ bytes: ArrayBuffer; format: string }>) => {
  try {
    if (!(data.bytes instanceof ArrayBuffer) || !data.bytes.byteLength || data.bytes.byteLength > 1_000_000 ||
        !["pygimli-ert-ohm", "pygimli-traveltime-sgt"].includes(data.format))
      throw new Error("Select a supported profile of at most 1,000,000 bytes.");
    const base = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";
    const module = await import(/* @vite-ignore */ base + "pyodide.mjs") as { loadPyodide(o: { indexURL: string }): Promise<Runtime> };
    const runtime = await module.loadPyodide({ indexURL: base });
    await runtime.loadPackage(["numpy"]);
    const encode = (s: string) => new TextEncoder().encode(s);
    const sourceFiles = { profile_qc: screen, ert, traveltime, profile_mesh: mesh, sources };
    const sourceHashes: Record<string, string> = {};
    runtime.FS.mkdirTree("/app/data-pipeline");
    for (const [name, code] of Object.entries(sourceFiles)) {
      runtime.FS.writeFile("/app/data-pipeline/" + name + ".py", encode(code));
      sourceHashes[name] = await hash(encode(code));
    }
    runtime.FS.writeFile("/profile.input", new Uint8Array(data.bytes));
    runtime.FS.writeFile("/format.txt", encode(data.format));
    const json = await runtime.runPythonAsync<string>(`
import sys, json
sys.path.insert(0, "/app/data-pipeline")
from profile_qc import screen_profile
with open("/format.txt", encoding="utf-8") as f: fmt = f.read()
with open("/profile.input", "rb") as f: raw = f.read()
json.dumps(screen_profile(raw, fmt), allow_nan=False)
`);
    self.postMessage({ ok: true, screen: JSON.parse(json), source_sha256: await hash(data.bytes),
      execution: { runtime: "pyodide-0.29.5", source_sha256: sourceHashes, lane: "browser-local-qc" } });
  } catch (error) {
    self.postMessage({ ok: false, error: error instanceof Error ? error.message : String(error) });
  }
};
