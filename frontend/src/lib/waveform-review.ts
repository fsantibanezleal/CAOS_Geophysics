export interface WaveformCandidate {
  on: number; end: number; peak: number; ratio: number; utc: string;
  truncatedStart: boolean; truncatedEnd: boolean;
}
export interface TimeBand { start: number; end: number; kind: "edge" | "candidate" }

/** Candidate indices and the edge mask share the conditioning-window sample grid. */
export function waveformReview(candidates: unknown[] | null, channel: number, rate: number, mask: number[]) {
  if (!Array.isArray(candidates) || !Number.isFinite(rate) || rate <= 0 || !mask.length ||
      mask.some(v => v !== 0 && v !== 1)) throw new Error("Invalid waveform review grid");
  const rows: WaveformCandidate[] = [];
  for (const value of candidates) {
    if (!value || typeof value !== "object") throw new Error("Invalid waveform candidate");
    const c = value as Record<string, unknown>;
    if (!Number.isInteger(c.channel_index) || Number(c.channel_index) < 0 || Number(c.channel_index) > 2)
      throw new Error("Invalid waveform candidate channel");
    if (c.channel_index !== channel) continue;
    const { on_index: on, off_exclusive_index: end, peak_index: peak } = c;
    if (typeof on !== "number" || typeof end !== "number" || typeof peak !== "number" ||
        ![on, end, peak].every(Number.isInteger) || on < 0 || on > peak || peak >= end || end > mask.length ||
        typeof c.peak_ratio !== "number" || !Number.isFinite(c.peak_ratio) || c.peak_ratio < 0 ||
        typeof c.on_utc !== "string" || typeof c.truncated_at_valid_start !== "boolean" ||
        typeof c.truncated_at_valid_end !== "boolean" || c.phase !== null || c.timing_sigma_s !== null ||
        typeof c.on_relative_s !== "number" || !Number.isFinite(c.on_relative_s) ||
        Math.abs(c.on_relative_s - on / rate) > 1e-9 || !mask[on] || !mask[peak])
      throw new Error("Invalid waveform candidate interval");
    rows.push({on, end, peak, ratio:c.peak_ratio, utc:c.on_utc,
      truncatedStart:c.truncated_at_valid_start, truncatedEnd:c.truncated_at_valid_end});
  }
  const edges: TimeBand[] = [];
  for (let i = 0; i < mask.length;) {
    if (mask[i]) { i++; continue; }
    const start = i;
    while (i < mask.length && !mask[i]) i++;
    edges.push({start:start / rate, end:i / rate, kind:"edge"});
  }
  if (!mask.includes(1) || edges.length > 2 || edges.some(e => e.start > 0 && e.end < mask.length / rate))
    throw new Error("Invalid waveform edge mask");
  return {rows, edges};
}
