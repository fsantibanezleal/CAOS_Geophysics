import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { parseTruxtonQc, plotExtent, TRUXTON_QC_SHA256 } from "../api/truxton-gravity-qc";
import { stationMeanSigma } from "../lib/truxton-uncertainty";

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
  it("reproduces the native conditional station-gravity uncertainty", () => {
    const sigmas = parseTruxtonQc(JSON.parse(raw.toString("utf8"))).stations.map(s => s.station_gravity_sd_mgal);
    expect(stationMeanSigma(sigmas, 0)).toBeCloseTo(0.002362, 6);
    expect(stationMeanSigma(sigmas, 0.1)).toBeCloseTo(0.009047, 6);
    expect(stationMeanSigma(sigmas, 1)).toBeCloseTo(0.027718, 6);
    expect(() => stationMeanSigma([0], 0)).toThrow();
    expect(() => stationMeanSigma([1], 1.1)).toThrow();
  });
});
