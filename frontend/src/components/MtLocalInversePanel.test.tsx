import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { MtLocalInversePanel, mtInverseDisplay, mtInverseParameters } from "./MtLocalInversePanel";

const controls = { layers: "2" as const, thickness: "350", first: "120", second: "12",
  beta: "0.05", samples: "20", seed: "61001" };
const params = mtInverseParameters(controls);
const frequencies = Array.from({ length: 12 }, (_, i) => i + 1);
const curve = { apparent: frequencies.map(() => 100), phase: frequencies.map(() => 45) };
const fixture = {
  schema: "caos/edi-preliminary-inverse/v1", official_parser_verified: false, truth: null,
  screen: { frequencies_hz: frequencies, observed: { xy: curve },
    provenance: { source_sha256: "a".repeat(64), official_parser_verified: false },
    compatibility: { passes_screen: true } },
  inverse: { model: [110, 15], predicted: curve, metrics: { active_component_wrms: 1, withheld_component_wrms: 2 },
    solver: { success: true, stop_reason: "converged" }, identifiability: { status: "unresolved" },
    uncertainty: { status: "computed" } },
  evaluation_protocol: { training_mask: frequencies.map((_, i) => i % 5 !== 4) },
};

describe("preliminary MT inverse panel", () => {
  it("builds fixed thickness parameters and rejects invalid bounds", () => {
    expect(params.thickness_m).toEqual([350]);
    expect(mtInverseParameters({ ...controls, layers: "1" }).initial_ohm_m).toEqual([120]);
    for (const changes of [{ thickness: "1" }, { first: "6000" }, { beta: "" },
      { samples: "19" }, { seed: "-1" }, { seed: "1.5" }])
      expect(() => mtInverseParameters({ ...controls, ...changes })).toThrow();
  });

  it("checks the preliminary response and rejects invalid results", () => {
    const result = mtInverseDisplay(fixture, params);
    expect(result.model).toEqual([110, 15]);
    expect(result.withheldWrms).toBe(2);
    expect(result.training[4]).toBe(false);
    expect(() => mtInverseDisplay({ ...fixture, official_parser_verified: true }, params)).toThrow();
    expect(() => mtInverseDisplay({ ...fixture, inverse: { ...fixture.inverse, model: [110] } }, params)).toThrow();
    expect(() => mtInverseDisplay({ ...fixture, screen: { ...fixture.screen, frequencies_hz: [1] } }, params)).toThrow();
  });

  it("renders bilingual exploratory controls before a screen passes", () => {
    const en = renderToStaticMarkup(<MtLocalInversePanel es={false} file={null} options={null} screenPassed={false}/>);
    const es = renderToStaticMarkup(<MtLocalInversePanel es file={null} options={null} screenPassed={false}/>);
    expect(en).toContain("Preliminary 1D inversion");
    expect(es).toContain("Inversión 1D preliminar");
    expect(es).toContain("disabled");
  });
});
