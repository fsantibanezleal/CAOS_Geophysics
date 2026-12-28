import { runMtLocal, type MtLocalOptions } from "./mt-local";
import { hashSelectedEdi } from "./mt-file-identity";
import { checkedPreview, MAX_BYTES, MIN_BYTES, type Preview, type Scores } from "./mt-preflight-display";

export const MAX_STATIONS = 6;
export type StationScreen = {
  filename: string;
  sha256: string;
  bytes: number;
  status: "screened" | "duplicate_station" | "error";
  error?: string;
  preview?: Preview;
  scores?: Scores;
};

/** Local exploratory admission only. Official M06 requires an independent M05 receipt. */
export function canExploreStation(row: StationScreen | undefined): boolean {
  return !!row && row.status === "screened" && row.scores?.passes_screen === true && !!row.preview
    && row.preview.frequencies_hz.length >= 12 && row.preview.frequencies_hz.length <= 64;
}

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const hash = (v: unknown): v is string => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);

/** Sequential bounded workers keep peak memory limited. Every input remains in the receipt. */
export async function screenMtCollection(files: File[], options: MtLocalOptions, signal: AbortSignal): Promise<StationScreen[]> {
  if (files.length < 2 || files.length > MAX_STATIONS) throw new Error("Select 2 to 6 EDI files.");
  if (files.some(f => f.size < MIN_BYTES || f.size > MAX_BYTES || !/\.edi$/i.test(f.name)))
    throw new Error("Each EDI must be 128 bytes to 5 MiB.");
  const rows: StationScreen[] = [];
  for (const file of files) {
    signal.throwIfAborted();
    const digest = await hashSelectedEdi(file, signal);
    const row: StationScreen = { filename: file.name, bytes: file.size, sha256: digest, status: "error" };
    rows.push(row);
    try {
      const raw = await runMtLocal(file, options, signal);
      signal.throwIfAborted();
      if (!record(raw) || !record(raw.browser_execution) || raw.browser_execution.original_sha256 !== digest ||
          raw.browser_execution.lane !== "browser-local-preliminary" ||
          !record(raw.browser_execution.source_sha256) ||
          !["edi_preflight", "electromagnetics", "geology", "mt_local_inverse"]
            .every(key => hash((raw.browser_execution as { source_sha256: Record<string, unknown> }).source_sha256[key])))
        throw new Error("Worker execution identity does not match the source.");
      const { preview, scores } = checkedPreview(raw, digest, file.size);
      if (!preview.id.trim()) throw new Error("Missing EDI station identity.");
      Object.assign(row, { status: "screened", preview, scores });
    } catch (error) {
      signal.throwIfAborted();
      row.error = error instanceof Error ? error.message : String(error);
    }
  }
  const counts = new Map<string, number>();
  for (const row of rows) if (row.preview) {
    const id = row.preview.id.trim().toLowerCase();
    counts.set(id, (counts.get(id) ?? 0) + 1);
  }
  for (const row of rows) if (row.preview && counts.get(row.preview.id.trim().toLowerCase())! > 1)
    row.status = "duplicate_station";
  return rows;
}

/** Nearest actual sample in log-frequency space. No interpolation or extrapolation. */
export function nearestFrequency(frequencies: number[], targetHz: number): number {
  if (!Number.isFinite(targetHz) || targetHz <= 0 || !frequencies.length ||
      frequencies.some(v => !Number.isFinite(v) || v <= 0)) throw new Error("Invalid frequency axis.");
  return frequencies.reduce((best, f, i) =>
    Math.abs(Math.log(f / targetHz)) < Math.abs(Math.log(frequencies[best] / targetHz)) ? i : best, 0);
}

export function mtSample(preview: Preview, index: number) {
  const f = preview.frequencies_hz[index];
  const re = preview.tensor.real[index], im = preview.tensor.imag[index];
  const magnitude2 = re[0][1] ** 2 + im[0][1] ** 2;
  return { frequency_hz: f, rotation_deg: preview.tensor.rotation_deg[index],
    xy_apparent_ohm_m: magnitude2 / (4 * Math.PI * 1e-7 * 2 * Math.PI * f),
    xy_phase_deg: Math.atan2(im[0][1], re[0][1]) * 180 / Math.PI };
}
