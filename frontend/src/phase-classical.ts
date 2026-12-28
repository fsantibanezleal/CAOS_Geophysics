import { PHASE_RATE_HZ, PHASE_SAMPLES, type PhaseTrace } from "./phase-picker";

export interface ClassicalPhaseResult {
  characteristic: Float64Array;
  picks: { P: number | null; S: number | null };
}

/** M08 squared-energy trailing STA/LTA, matching data-pipeline/phase_picking.py.
 * Picks are upward crossings, with provisional phase labels and no reference times.
 */
export function runClassicalPhase(trace: PhaseTrace): ClassicalPhaseResult {
  if (trace.channels.some(channel => channel.length !== PHASE_SAMPLES))
    throw new Error("M08 requires three 6,000-sample components");
  const short = 12, long = 120, separation = 40, threshold = 2.5;
  const cumulative = new Float64Array(PHASE_SAMPLES + 1);
  const characteristic = new Float64Array(PHASE_SAMPLES);
  for (let i = 0; i < PHASE_SAMPLES; i++) {
    const energy = trace.channels.reduce((sum, channel) => sum + channel[i] * channel[i], 0);
    if (!Number.isFinite(energy)) throw new Error("M08 requires finite waveform samples");
    cumulative[i + 1] = cumulative[i] + energy;
  }
  let p: number | null = null, s: number | null = null;
  for (let i = long - 1; i < PHASE_SAMPLES; i++) {
    const sta = (cumulative[i + 1] - cumulative[i + 1 - short]) / short;
    const lta = (cumulative[i + 1] - cumulative[i + 1 - long]) / long;
    characteristic[i] = sta / Math.max(lta, 1e-12);
    if (i > 0 && characteristic[i] >= threshold && characteristic[i - 1] < threshold) {
      if (p === null) p = i;
      else if (s === null && i >= p + separation) s = i;
    }
  }
  return { characteristic, picks: { P: p === null ? null : p / PHASE_RATE_HZ,
    S: s === null ? null : s / PHASE_RATE_HZ } };
}
