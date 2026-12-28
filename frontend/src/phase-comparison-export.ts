import { PHASE_RATE_HZ, PHASE_SAMPLES, PHASE_THRESHOLD, sha256, type PhaseScores, type PhaseTrace } from "./phase-picker";
import type { ClassicalPhaseResult } from "./phase-classical";

/** Export the actual normalized input identity and paired picks, without treating analyst labels as truth. */
export async function phaseComparisonExport(trace: PhaseTrace, learned: PhaseScores, classical: ClassicalPhaseResult,
  model: { sha256: string; source: "curated" | "local" },
  analyst: { P: number | null; S: number | null } | null) {
  const bytes = new ArrayBuffer(3 * PHASE_SAMPLES * 4);
  const view = new DataView(bytes);
  trace.input.forEach((value, i) => view.setFloat32(i * 4, value, true));
  return {
    schema: "caos.phase-matched-comparison.v1", trace_id: trace.traceId, source: trace.source,
    input: { normalized_float32_le_sha256: await sha256(bytes), sample_rate_hz: PHASE_RATE_HZ,
      samples: PHASE_SAMPLES, components: ["E", "N", "Z"], representation: trace.representation,
      start_utc: trace.startUtc ?? null },
    model, units: "seconds relative to window start",
    M08: { sta_s: 0.12, lta_s: 1.2, threshold: 2.5, minimum_ps_s: 0.4, picks_s: classical.picks },
    M13: { thresholds: { P: PHASE_THRESHOLD, S: PHASE_THRESHOLD }, minimum_ps_s: 0.4,
      picks_s: { P: learned.picks.P === null ? null : learned.picks.P / PHASE_RATE_HZ,
        S: learned.picks.S === null ? null : learned.picks.S / PHASE_RATE_HZ },
      peaks: learned.peaks, reasons: learned.reasons },
    analyst_reference_s: analyst, analyst_reference_is_ground_truth: false,
  };
}
