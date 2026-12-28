import { expect, it } from "vitest";
import { phaseComparisonExport } from "../phase-comparison-export";
import { PHASE_SAMPLES, validateProbabilities, type PhaseTrace } from "../phase-picker";
import { runClassicalPhase } from "../phase-classical";

it("binds paired picks to the normalized input and preserves abstentions", async () => {
  const channels: PhaseTrace["channels"] = [new Float32Array(PHASE_SAMPLES),
    new Float32Array(PHASE_SAMPLES), new Float32Array(PHASE_SAMPLES)];
  const trace: PhaseTrace = { traceId: "local", source: "test", representation: "normalized", channels,
    input: new Float32Array(3 * PHASE_SAMPLES) };
  const probabilities = new Float32Array(3 * PHASE_SAMPLES);
  probabilities.fill(1, 0, PHASE_SAMPLES);
  const result = await phaseComparisonExport(trace, validateProbabilities(probabilities, [1, 3, PHASE_SAMPLES]),
    runClassicalPhase(trace), { sha256: "a".repeat(64), source: "local" }, null,
    { filename: "trace.json", bytes: 123, sha256: "b".repeat(64) });
  expect(result.input.original_file).toEqual({ filename: "trace.json", bytes: 123, sha256: "b".repeat(64) });
  expect(result.input.normalized_float32_le_sha256).toMatch(/^[0-9a-f]{64}$/);
  expect(result.M08.picks_s).toEqual({ P: null, S: null });
  expect(result.M13.picks_s).toEqual({ P: null, S: null });
  expect(result.analyst_reference_s).toBeNull();
  expect(result.analyst_reference_is_ground_truth).toBe(false);
  trace.analystReference = { P: 7, S: 12, source: "Analyst log" };
  const compared = await phaseComparisonExport(trace, validateProbabilities(probabilities, [1, 3, PHASE_SAMPLES]),
    runClassicalPhase(trace), { sha256: "a".repeat(64), source: "local" }, null);
  expect(compared.analyst_reference_s).toEqual({ P: 7, S: 12 });
  expect(compared.analyst_reference_source).toBe("Analyst log");
});
