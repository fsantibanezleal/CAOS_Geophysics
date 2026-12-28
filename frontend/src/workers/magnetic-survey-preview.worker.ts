/// <reference types="vite/client" />
import intake from "../../../data-pipeline/magnetic_survey_intake.py?raw";
import protocol from "../../../data-pipeline/magnetic_survey_json.py?raw";
import geometry from "../../../data-pipeline/magnetic_survey.py?raw";
import preview from "../../../data-pipeline/magnetic_survey_preview.py?raw";

const base = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";
type Runtime = { FS: { writeFile(path: string, bytes: Uint8Array): void };
  runPythonAsync<T>(code: string): Promise<T> };

const scope = self as unknown as { onmessage: (event: MessageEvent<{ metadata: ArrayBuffer; table: ArrayBuffer }>) => void;
  postMessage(value: unknown): void };

scope.onmessage = async ({ data }) => {
  try {
    if (!(data.metadata instanceof ArrayBuffer) || data.metadata.byteLength < 1 || data.metadata.byteLength > 1048576 ||
        !(data.table instanceof ArrayBuffer) || data.table.byteLength < 1 || data.table.byteLength > 4194304)
      throw new Error("M04 preview requires metadata up to 1 MiB and CSV up to 4 MiB.");
    scope.postMessage({ stage: "runtime" });
    const moduleUrl = `${base}pyodide.mjs`;
    const module = await import(/* @vite-ignore */ moduleUrl) as { loadPyodide(options: { indexURL: string }): Promise<Runtime> };
    const runtime = await module.loadPyodide({ indexURL: base });
    const encoder = new TextEncoder();
    for (const [name, source] of Object.entries({ magnetic_survey_intake: intake, magnetic_survey_json: protocol,
      magnetic_survey: geometry, magnetic_survey_preview: preview })) runtime.FS.writeFile(`/${name}.py`, encoder.encode(source));
    runtime.FS.writeFile("/metadata.json", new Uint8Array(data.metadata));
    runtime.FS.writeFile("/acquisition.csv", new Uint8Array(data.table));
    scope.postMessage({ stage: "preview" });
    const result = await runtime.runPythonAsync<string>(`
import sys, json
if "/" not in sys.path: sys.path.insert(0, "/")
from magnetic_survey_preview import preview
from magnetic_survey_json import InputError
try:
    with open("/metadata.json", "rb") as m, open("/acquisition.csv", "rb") as t:
        answer = {"result": preview(m.read(), t.read())}
except InputError as error:
    answer = {"error": str(error)}
except (ValueError, UnicodeError, TypeError, KeyError) as error:
    answer = {"error": str(error)}
json.dumps(answer, allow_nan=False, separators=(",", ":"))
`);
    scope.postMessage(JSON.parse(result));
  } catch (error) { scope.postMessage({ error: error instanceof Error ? error.message : String(error) }); }
};
