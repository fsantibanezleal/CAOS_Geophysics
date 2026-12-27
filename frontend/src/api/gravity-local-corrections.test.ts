import { describe, expect, it } from "vitest";
import { correctGravity, normalGravity, parseGravityCsv, PLATE } from "./gravity-local-corrections";
import oracle from "./gravity-normal-oracle.json";
import correctionOracle from "./gravity-correction-oracle.json";
import heightTerrainOracle from "./gravity-height-terrain-oracle.json";

const header = "station_id,latitude_deg,longitude_deg,receiver_height_m,surface_height_m,gravity_mgal,gravity_sigma_mgal,receiver_sigma_m,surface_sigma_m,latitude_sigma_deg";
const csv = header + '\n"A,1",45,1,1234,1200,980250,0.1,0.2,0.3,0.001\nB,0,2,0,0,978033,0.1,0,0,0\n';
const options = { target: "bouguer_disturbance" as const, density: 2670, densitySigma: 20, uncertainty: "independent" as const };

describe("M01 local corrections", () => {
  it("matches native orthometric conversion and signed terrain residuals", () => {
    const input = heightTerrainOracle.stations.map(r => ({ id:r.station_id, latitude:r.latitude_deg, longitude:r.longitude_deg,
      receiver:r.receiver_height_m, surface:r.surface_height_m, gravity:r.original_value, gravitySigma:r.gravity_sigma,
      receiverSigma:r.receiver_sigma_m, surfaceSigma:r.surface_sigma_m, latitudeSigma:r.latitude_sigma_deg,
      geoid:r.geoid_m, geoidSigma:r.geoid_sigma_m }));
    for (const c of heightTerrainOracle.cases) {
      const terrain = c.target === "terrain_adjusted_disturbance";
      const rows = correctGravity(input.map((r,i) => ({...r, terrainAddition:heightTerrainOracle.terrain.additions_mgal[i], terrainSigma:heightTerrainOracle.terrain.sigma_mgal[i]})), {
        target:c.target as "gravity_disturbance" | "bouguer_disturbance" | "terrain_adjusted_disturbance",
        uncertainty:c.model === "independent_first_order" ? "independent" : "conservative", density:2670, densitySigma:20,
        heightDatum:"orthometric", geoidModel:"Authored synthetic geoid control",
        ...(terrain ? {terrain:{density:2670, sourceSha256:heightTerrainOracle.terrain.source_sha256, method:heightTerrainOracle.terrain.method}} : {}) });
      rows.forEach((r,i) => {
        expect(Math.abs(r.value-c.values[i])).toBeLessThan(0.00002);
        expect(Math.abs(r.sigma-c.sigma[i])).toBeLessThan(0.00002);
      });
    }
  });
  it("requires explicit geoid and compatible terrain provenance", () => {
    const text = csv.replace(header, header + ",geoid_m,geoid_sigma_m,terrain_residual_mgal,terrain_sigma_mgal")
      .replace("0.001\n", "0.001,30,0.5,-2,0.2\n").replace("0,0,0\n", "0,0,0,0,0.5,1,0.1\n");
    const settings = {...options, target:"terrain_adjusted_disturbance" as const, heightDatum:"orthometric" as const,
      geoidModel:"Control", uncertainty:"conservative" as const, terrain:{density:2670, sourceSha256:"a".repeat(64), method:"Control"}};
    const input = parseGravityCsv(text, settings);
    expect(correctGravity(input, settings)[0].value).toBeLessThan(correctGravity(input, {...settings, target:"bouguer_disturbance"})[0].value);
    expect(() => correctGravity(input, {...settings, geoidModel:""})).toThrow();
    expect(() => correctGravity(input, {...settings, uncertainty:"independent"})).toThrow();
    expect(() => correctGravity(input, {...settings, terrain:{...settings.terrain, density:2500}})).toThrow();
    expect(() => parseGravityCsv(csv, settings)).toThrow();
  });
  it("matches the native M01 processor for both targets and uncertainty models", () => {
    const input = correctionOracle.stations.map(r => ({
      id:r.station_id, latitude:r.latitude_deg, longitude:r.longitude_deg,
      receiver:r.receiver_height_m, surface:r.surface_height_m, gravity:r.original_value,
      gravitySigma:r.gravity_sigma, receiverSigma:r.receiver_sigma_m,
      surfaceSigma:r.surface_sigma_m, latitudeSigma:r.latitude_sigma_deg,
    }));
    for (const c of correctionOracle.cases) {
      const rows = correctGravity(input, {target:c.target as typeof options.target | "gravity_disturbance",
        uncertainty:c.model === "independent_first_order" ? "independent" : "conservative", density:2670, densitySigma:20});
      rows.forEach((r,i) => {
        expect(Math.abs(r.value-c.values[i])).toBeLessThan(0.00002);
        expect(Math.abs(r.sigma-c.sigma[i])).toBeLessThan(0.00002);
      });
    }
  });
  it("matches the complete pinned Boule latitude-height reference grid", () => {
    expect(oracle.engine).toBe("boule==0.5.0");
    for (const [lat, h, expected] of oracle.values)
      expect(Math.abs(normalGravity(lat,h)-expected)).toBeLessThan(0.00002);
  });
  it("supports the upper height boundary without evaluating beyond it", () => {
    const input = parseGravityCsv(csv.replace("1234,1200","100000,1200"));
    expect(Number.isFinite(correctGravity(input, options)[0].sigma)).toBe(true);
  });
  // Frozen values from unmodified Boule 0.5.0, WGS84.normal_gravity.
  it.each([[0,0,978032.533590406],[0,1234,977651.6099593572],[45,1234,980239.1246159421],
    [90,10000,980142.3350923487],[-67.3,10000,979366.4537357856]])(
    "matches Boule at latitude %s and height %s", (lat,h,expected) => {
      expect(Math.abs(normalGravity(lat,h)-expected)).toBeLessThan(0.00001);
    });
  it("preserves source identity and propagates density and height contributions", () => {
    const input = parseGravityCsv(csv), rows = correctGravity(input, options);
    expect(input[0].id).toBe("A,1");
    expect(rows[0].plate).toBeCloseTo(2*Math.PI*6.6743e-11*1e5*2670*1200, 10);
    expect(rows[0].value).toBeCloseTo(980250-980239.1246159421-PLATE*2670*1200, 6);
    expect(rows[0].sigma).toBeCloseTo(Math.hypot(...Object.values(rows[0].components)), 10);
    const conservative = correctGravity(input, {...options, uncertainty:"conservative"});
    expect(conservative[0].sigma).toBeGreaterThan(rows[0].sigma);
    const disturbance = correctGravity(input, {...options, target:"gravity_disturbance"});
    expect(disturbance[0].plate).toBe(0);
    expect(disturbance[0].value).toBeCloseTo(disturbance[0].disturbance, 10);
    expect(input[0].gravity).toBe(980250);
  });
  it.each([
    header + "\\n", csv.replace("1234,1200","1200,1234"), csv.replace("980250","NaN"),
    csv.replace("B,0,2","B,45,1"), csv.replace("0.1,0.2","-0.1,0.2"), csv.replace('"A,1"','"A,1'),
  ])("rejects invalid source data", bad => expect(() => parseGravityCsv(bad)).toThrow());
  it("rejects invalid density", () => expect(() => correctGravity(parseGravityCsv(csv), {...options,density:-1})).toThrow());
});
