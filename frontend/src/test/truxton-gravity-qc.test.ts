import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { parseTruxtonQc, plotExtent, TRUXTON_QC_SHA256 } from "../api/truxton-gravity-qc";

const raw = readFileSync(new URL("../../../data/derived/field/truxton/browser.json", import.meta.url));

describe("Truxton QC public view", () => {
  it("pins all source-bound stations and keeps inversion closed", () => {
    expect(createHash("sha256").update(raw).digest("hex")).toBe(TRUXTON_QC_SHA256);
    const qc = parseTruxtonQc(JSON.parse(raw.toString("utf8")));
    expect(qc.stations).toHaveLength(149);
    expect(qc.screen.model_eligible).toBe(false);
    expect(qc.coordinate_check.max_difference_m).toBeCloseTo(1.833327, 5);
  });
  it("rejects altered identities, missing coordinates and unsupported admission", () => {
    const data = JSON.parse(raw.toString("utf8"));
    data.stations[1].station = data.stations[0].station;
    expect(() => parseTruxtonQc(data)).toThrow();
    const missing = JSON.parse(raw.toString("utf8"));
    delete missing.stations[0].enu_u_m;
    expect(() => parseTruxtonQc(missing)).toThrow();
    const admitted = JSON.parse(raw.toString("utf8"));
    admitted.screen.model_eligible = true;
    expect(() => parseTruxtonQc(admitted)).toThrow();
  });
  it("keeps constant plot axes finite", () => {
    expect(plotExtent([2, 2])).toEqual([1.5, 2.5]);
  });
});
