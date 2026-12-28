import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { runClassicalPhase } from "../phase-classical";
import { parseNormalizedF32, parsePhaseManifest } from "../phase-picker";
import reference from "./fixtures/m08-steady-reference.json";

const assets = resolve("../data/derived/phase/browser-assets/stead");
const manifest = parsePhaseManifest(JSON.parse(readFileSync(resolve(assets, "manifest.json"), "utf8")));

describe("M08 browser/native matched-input parity", () => {
  it("matches native picks and sampled STA/LTA on every preselected QC-valid trace", () => {
    expect(reference.records).toHaveLength(23);
    for (const row of reference.records) {
      const entry = manifest.records.find(item => item.waveform_file === row.file);
      expect(entry?.status).toBe("qc-valid");
      const bytes = readFileSync(resolve(assets, row.file));
      expect(createHash("sha256").update(bytes).digest("hex")).toBe(row.sha256);
      const buffer = Uint8Array.from(bytes).buffer;
      const result = runClassicalPhase(parseNormalizedF32(buffer, entry!));
      for (const phase of ["P", "S"] as const)
        if (row.picks[phase] === null) expect(result.picks[phase]).toBeNull();
        else expect(result.picks[phase]).toBeCloseTo(row.picks[phase]!, 10);
      for (const [index, value] of row.samples)
        expect(result.characteristic[index]).toBeCloseTo(value, 8);
    }
  });
});
