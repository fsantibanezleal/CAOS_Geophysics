export type ProfileFormat = "pygimli-ert-ohm" | "pygimli-traveltime-sgt";
export const PROFILE_MAX_BYTES = 1_000_000;
export type ProfileScreen = {
  coordinate_frame: string; quantity: string; arrays: Record<string, number[] | number[][]>;
  qc: Record<string, unknown>; uncertainty: { status: "not_supplied"; values: null };
  inversion_performed: false; model_eligible: false;
};
export type ProfileQcResult = { screen: ProfileScreen; source_sha256: string;
  execution: { runtime: string; source_sha256: Record<string, string>; lane: string } };

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const hex = (v: unknown): v is string => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
async function sha(bytes: ArrayBuffer) {
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)), b => b.toString(16).padStart(2, "0")).join("");
}

export async function runProfileQc(file: File, format: ProfileFormat, signal?: AbortSignal): Promise<ProfileQcResult> {
  if (!(file instanceof File) || !file.size || file.size > PROFILE_MAX_BYTES ||
      !file.name.toLowerCase().endsWith(format === "pygimli-ert-ohm" ? ".ohm" : ".sgt"))
    throw new Error("Select a matching .ohm or .sgt file of at most 1,000,000 bytes.");
  if (signal?.aborted) throw new DOMException("Cancelled.", "AbortError");
  const bytes = await file.arrayBuffer(), digest = await sha(bytes);
  if (signal?.aborted) throw new DOMException("Cancelled.", "AbortError");
  const worker = new Worker(new URL("../workers/profile-qc.worker.ts", import.meta.url), { type: "module" });
  const value = await new Promise<unknown>((resolve, reject) => {
    const finish = () => { clearTimeout(timeout); signal?.removeEventListener("abort", abort); worker.terminate(); };
    const abort = () => { finish(); reject(new DOMException("Cancelled.", "AbortError")); };
    const timeout = setTimeout(() => { finish(); reject(new Error("Profile QC exceeded 180 seconds.")); }, 180000);
    worker.onerror = event => { finish(); reject(new Error(event.message || "Profile QC worker failed.")); };
    signal?.addEventListener("abort", abort, { once: true });
    worker.onmessage = ({ data }: MessageEvent<{ ok: boolean; error?: string }>) => {
      finish();
      if (data.ok) resolve(data); else reject(new Error(data.error || "Profile QC failed."));
    };
    worker.postMessage({ bytes, format }, [bytes]);
  });
  if (!record(value) || value.source_sha256 !== digest || !record(value.screen) || !record(value.execution))
    throw new Error("Profile source identity verification failed.");
  const s = value.screen, e = value.execution;
  const sensorKey = format === "pygimli-ert-ohm" ? "sensor_xz_m" : "sensor_xy_m";
  const pairKey = format === "pygimli-ert-ohm" ? "abmn_zero_based" : "shot_geophone_zero_based";
  const obsKey = format === "pygimli-ert-ohm" ? "resistance_ohm" : "time_s";
  if (!record(s.arrays) || !record(s.qc) || !record(s.uncertainty) || s.uncertainty.status !== "not_supplied" ||
      s.uncertainty.values !== null || s.inversion_performed !== false || s.model_eligible !== false ||
      typeof s.coordinate_frame !== "string" || typeof s.quantity !== "string" ||
      e.lane !== "browser-local-qc" || e.runtime !== "pyodide-0.29.5" || !record(e.source_sha256) ||
      !["profile_qc", "ert", "traveltime", "profile_mesh", "sources"].every(k => hex((e.source_sha256 as Record<string, unknown>)[k])))
    throw new Error("Invalid profile QC contract.");
  const sensors = s.arrays[sensorKey], pairs = s.arrays[pairKey], obs = s.arrays[obsKey];
  if (!Array.isArray(sensors) || sensors.length < 2 || !sensors.every(p => Array.isArray(p) && p.length === 2 && p.every(finite)) ||
      !Array.isArray(pairs) || pairs.length < 4 || !pairs.every(p => Array.isArray(p) &&
        p.length === (format === "pygimli-ert-ohm" ? 4 : 2) && p.every(i => Number.isInteger(i) && i >= 0 && i < sensors.length)) ||
      !Array.isArray(obs) || obs.length !== pairs.length || !obs.every(finite))
    throw new Error("Invalid profile geometry or observations.");
  return value as unknown as ProfileQcResult;
}
