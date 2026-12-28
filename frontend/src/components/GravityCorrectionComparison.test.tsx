import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { GravityCorrectionComparison } from "./GravityCorrectionComparison";
import type { GravityOptions } from "../api/gravity-local-corrections";

const options: GravityOptions = { target: "bouguer_disturbance", density: 2670,
  densitySigma: 0, uncertainty: "independent" };
const source = { filename: "control.csv", sha256: "a".repeat(64), citation: "Control", kind: "synthetic_control",
  instrument: { calibration: "applied", drift: "not_applicable", tide: "applied" }, instrumentCitation: "Control" };

describe("gravity comparison controls", () => {
  it("renders in English and Spanish without exposing unavailable terrain", () => {
    const props = { rows: [], options, source };
    const en = renderToStaticMarkup(<GravityCorrectionComparison {...props} es={false}/>);
    const es = renderToStaticMarkup(<GravityCorrectionComparison {...props} es/>);
    expect(en).toContain("Compare corrections on these stations");
    expect(es).toContain("Comparar correcciones en estas estaciones");
    expect(en).not.toContain("Terrain adjusted");
    expect(es).not.toContain("Ajustada por terreno");
  });

  it("offers terrain comparison when the source declares terrain", () => {
    const terrain: GravityOptions = { ...options, target: "terrain_adjusted_disturbance",
      uncertainty: "conservative", terrain: { density: 2670, sourceSha256: "a".repeat(64), method: "Control" } };
    const html = renderToStaticMarkup(<GravityCorrectionComparison es rows={[]} options={terrain} source={source}/>);
    expect(html).toContain("Ajustada por terreno");
  });
});
