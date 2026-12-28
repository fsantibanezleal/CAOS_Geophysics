/// <reference types="vite/client" />

// Run the exact Python profile kernel in a local WebAssembly worker; this
// module is never sent to a CAOS compute service.
import mswSource from "../../../data-pipeline/magnetic_profile_msw.py?raw";

const PYODIDE_VERSION = "0.29.5";
const PYODIDE_BASE = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const SAMPLE_LIMIT = 50_000;
const WINDOW_LIMIT = 10_000;

interface PyodideRuntime {
  FS: { writeFile(path: string, data: Uint8Array): void };
  loadPackage(packages: string[]): Promise<void>;
  runPythonAsync<T = unknown>(source: string): Promise<T>;
}

type Segment = { distanceM: number[]; horizontal: number[]; vertical: number[] };
type Request = { segments: Segment[]; sourceCount: number; sampleStride: number; windowSamples: number };
type Scope = {
  onmessage: ((event: MessageEvent<Request>) => void) | null;
  postMessage(value: unknown): void;
};
const scope = self as unknown as Scope;
let pyodidePromise: Promise<PyodideRuntime> | undefined;

function runtime(): Promise<PyodideRuntime> {
  pyodidePromise ??= (async () => {
    const module = await import(/* @vite-ignore */ `${PYODIDE_BASE}pyodide.mjs`) as {
      loadPyodide(options: { indexURL: string }): Promise<PyodideRuntime>;
    };
    const pyodide = await module.loadPyodide({ indexURL: PYODIDE_BASE });
    await pyodide.loadPackage(["numpy"]);
    pyodide.FS.writeFile("/magnetic_profile_msw.py", new TextEncoder().encode(mswSource));
    return pyodide;
  })().catch(error => {
    pyodidePromise = undefined;
    throw error;
  });
  return pyodidePromise;
}

const run = `
import json, sys
if "/" not in sys.path: sys.path.insert(0, "/")
import magnetic_profile_msw as msw
with open("/msw-request.json", "r", encoding="utf-8") as stream:
    request = json.load(stream)
results = []
for segment in request["segments"]:
    # The Fourier profile engine returns dT/dz with z positive up
    # (multiplier -|k|). Hansen-Simmonds uses positive-down source depth, so
    # negate that component before forming A=dT/dz+i*dT/dx.
    signal = [complex(-v, h) for h, v in zip(segment["horizontal"], segment["vertical"])]
    scan = msw.scan_analytic_signal_profile(
        segment["distanceM"], signal, request["sourceCount"],
        window_samples=request["windowSamples"], sample_stride=request["sampleStride"],
        window_advance=request["sampleStride"], max_relative_residual=0.25,
        max_condition_number=1e10,
    )
    clusters = msw.cluster_werner_roots(scan.candidates, radius_fraction=0.15, minimum_population=5)
    results.append({
        "attemptedWindows": scan.attempted_windows,
        "acceptedWindows": scan.accepted_windows,
        "rejectedReasons": scan.rejected_reasons,
        "medianRelativeL2Residual": scan.median_relative_l2_residual,
        "maximumRelativeL2Residual": scan.maximum_relative_l2_residual,
        "medianForwardRelativeL2Residual": scan.median_forward_relative_l2_residual,
        "maximumForwardRelativeL2Residual": scan.maximum_forward_relative_l2_residual,
        "maximumDesignConditionNumber": scan.maximum_design_condition_number,
        "candidates": [root.__dict__ for root in scan.candidates],
        "clusters": [cluster.__dict__ for cluster in clusters],
    })
json.dumps(results, allow_nan=False, separators=(",", ":"))
`;

scope.onmessage = async ({ data }: MessageEvent<Request>) => {
  try {
    const totalSamples = data.segments.reduce((sum, segment) => sum + segment.distanceM.length, 0);
    if (totalSamples > SAMPLE_LIMIT) throw new Error(`Browser MSW limit is ${SAMPLE_LIMIT.toLocaleString()} supported samples.`);
    if (![1, 2, 4, 8, 16].includes(data.sampleStride)) throw new Error("Window stride must be 1, 2, 4, 8, or 16.");
    if (![22, 175].includes(data.windowSamples)) throw new Error("Window observations must be 22 or 175.");
    const lastOffset = (data.windowSamples - 1) * data.sampleStride;
    const minWindowSamples = lastOffset + 1;
    const usableSegments = data.segments.filter(segment => segment.distanceM.length >= minWindowSamples);
    const selectedWindows = usableSegments.reduce((sum, segment) => {
      return sum + (segment.distanceM.length > lastOffset
        ? Math.ceil((segment.distanceM.length - lastOffset) / data.sampleStride) : 0);
    }, 0);
    if (!usableSegments.length)
      throw new Error(`No supported interval has the ${minWindowSamples}-row span required at stride ${data.sampleStride}.`);
    if (selectedWindows > WINDOW_LIMIT)
      throw new Error(`Selected stride creates ${selectedWindows.toLocaleString()} windows; increase the stride to stay within the ${WINDOW_LIMIT.toLocaleString()}-window browser bound.`);
    if (!Number.isInteger(data.sourceCount) || data.sourceCount < 1 || data.sourceCount > 3)
      throw new Error("Browser MSW supports 1–3 candidate contacts per window.");
    scope.postMessage({ stage: "loading-python-numpy" });
    const pyodide = await runtime();
    scope.postMessage({ stage: "solving-overlapping-windows-and-clustering-candidates" });
    pyodide.FS.writeFile("/msw-request.json", new TextEncoder().encode(JSON.stringify({ ...data, segments: usableSegments })));
    const result = await pyodide.runPythonAsync<string>(run);
    scope.postMessage({ result: JSON.parse(result), skippedShortSegments: data.segments.length - usableSegments.length });
  } catch (error) {
    scope.postMessage({ error: error instanceof Error ? error.message : String(error) });
  }
};
