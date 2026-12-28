import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { hashSelectedEdi, MtInverseEvaluation, MtLocalInversePanel, mtInverseDisplay, mtInverseParameters } from "./MtLocalInversePanel";

const controls = { layers: "2" as const, thickness: "350", first: "120", second: "12",
  beta: "0.05", samples: "20", seed: "61001" };
const params = mtInverseParameters(controls);
const frequencies = Array.from({ length: 12 }, (_, i) => i + 1);
const curve = { apparent: frequencies.map(() => 100), phase: frequencies.map(() => 45) };
const hash = "a".repeat(64);
const control = (initial: number[], model: number[]) => ({ initial_ohm_m: initial, model_ohm_m: model,
  training_objective: 2, training_component_wrms: 1.2, heldout_component_wrms: 3.4,
  solver_success: true, stop_reason: "converged" });
const fixture = {
  schema: "caos/edi-preliminary-inverse/v1", official_parser_verified: false, truth: null,
  parameters: params, browser_execution: { original_sha256: hash },
  screen: { frequencies_hz: frequencies, observed: { xy: curve },
    provenance: { source_sha256: "a".repeat(64), official_parser_verified: false },
    compatibility: { passes_screen: true } },
  inverse: { model: [110, 15], predicted: curve, metrics: { active_component_wrms: 1, withheld_component_wrms: 2 },
    solver: { success: true, stop_reason: "converged" }, identifiability: { status: "unresolved" },
    uncertainty: { status: "computed", requested: 20, completed: 20, confidence: 0.95,
      lower: [100, 10], upper: [120, 20] } },
  evaluation_protocol: { component: "xy", training_mask: frequencies.map((_, i) => i % 5 !== 4),
    halfspace_baseline: control([100], [90]),
    beta_sensitivity: { beta: 0.5, ...control([120, 12], [100, 20]) },
    thickness_sensitivity: [280, 420].map(h => ({ thickness_m: [h], ...control([120, 12], [110, 15]) })),
    other_component_check: { component: "sign-corrected Zyx", training_wrms: 1.5, withheld_wrms: 2.5,
      real_residual_sigma: frequencies.map(() => -2), imag_residual_sigma: frequencies.map(() => 1),
      used_for_selection: false } },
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
    const result = mtInverseDisplay(fixture, params, hash);
    expect(result.model).toEqual([110, 15]);
    expect(result.withheldWrms).toBe(2);
    expect(result.otherComponent.withheld).toBe(2.5);
    expect(result.training[4]).toBe(false);
    expect(result.bootstrap.interval).toEqual({ lower: [100, 10], upper: [120, 20] });
    expect(result.parameters).toEqual(params);
    expect(() => mtInverseDisplay({ ...fixture, official_parser_verified: true }, params, hash)).toThrow();
    expect(() => mtInverseDisplay({ ...fixture, inverse: { ...fixture.inverse, model: [110] } }, params, hash)).toThrow();
    expect(() => mtInverseDisplay({ ...fixture, screen: { ...fixture.screen, frequencies_hz: [1] } }, params, hash)).toThrow();
    expect(() => mtInverseDisplay(fixture, params, "b".repeat(64))).toThrow();
    expect(() => mtInverseDisplay({ ...fixture, parameters: { ...params, beta: 0.2 } }, params, hash)).toThrow();
    expect(() => mtInverseDisplay({ ...fixture, inverse: { ...fixture.inverse,
      uncertainty: { ...fixture.inverse.uncertainty, upper: [90, 20] } } }, params, hash)).toThrow();
  });

  it("hashes selected bytes and respects cancellation", async () => {
    const file = new File([new Uint8Array(128)], "control.edi");
    const controller = new AbortController();
    expect(await hashSelectedEdi(file, controller.signal)).toBe(
      "38723a2e5e8a17aa7950dc008209944e898f69a7bd10a23c839d341e935fd5ca");
    controller.abort();
    await expect(hashSelectedEdi(file, controller.signal)).rejects.toThrow();
    await expect(hashSelectedEdi(new File(["short"], "bad.edi"), new AbortController().signal)).rejects.toThrow();
  });

  it("displays actual baseline, one-at-a-time sensitivity and independent heldout scores", () => {
    const result = mtInverseDisplay(fixture, params, hash);
    expect(result.comparisons.beta.value).toBe(0.5);
    expect(result.comparisons.thickness.map(v => v.thickness)).toEqual([[280], [420]]);
    expect(result.otherComponent.realResidual).toEqual(frequencies.map(() => -2));
    const html = renderToStaticMarkup(<MtInverseEvaluation result={result} es={false}/>);
    for (const label of ["Halfspace control", "β = 0.5", "h = 280 m", "h = 420 m", "Zxy", "Zyx", "2.5", "3.4"])
      expect(html).toContain(label);
    expect(html).toContain("excluded from fitting and selection");
    expect(renderToStaticMarkup(<MtInverseEvaluation result={result} es/>)).toContain("Control de semiespacio");
  });

  it("retains failed control status and rejects malformed or mismatched protocol data", () => {
    const protocol = fixture.evaluation_protocol;
    const failed = { ...protocol.beta_sensitivity, solver_success: false, stop_reason: "budget" };
    const result = mtInverseDisplay({ ...fixture, evaluation_protocol: { ...protocol, beta_sensitivity: failed } }, params, hash);
    expect(renderToStaticMarkup(<MtInverseEvaluation result={result} es={false}/>)).toContain("Failed · budget");
    for (const changes of [
      { halfspace_baseline: null }, { beta_sensitivity: { ...protocol.beta_sensitivity, beta: 0.05 } },
      { thickness_sensitivity: [] }, { training_mask: frequencies.map(() => true) },
      { other_component_check: { ...protocol.other_component_check, used_for_selection: true } },
      { other_component_check: { ...protocol.other_component_check, real_residual_sigma: [0] } },
    ]) expect(() => mtInverseDisplay({ ...fixture, evaluation_protocol: { ...protocol, ...changes } }, params, hash)).toThrow();
  });

  it("does not invent thickness controls for a halfspace", () => {
    const half = mtInverseParameters({ ...controls, layers: "1" });
    const protocol = fixture.evaluation_protocol;
    const result = mtInverseDisplay({ ...fixture, parameters: half, inverse: { ...fixture.inverse, model: [90],
      uncertainty: { ...fixture.inverse.uncertainty, lower: [80], upper: [100] } },
      evaluation_protocol: { ...protocol, beta_sensitivity: { beta: 0.5, ...control([120], [90]) },
        thickness_sensitivity: [] } }, half, hash);
    expect(renderToStaticMarkup(<MtInverseEvaluation result={result} es={false}/>)).toContain("Thickness sensitivity is unavailable");
  });

  it("renders bilingual exploratory controls before a screen passes", () => {
    const en = renderToStaticMarkup(<MtLocalInversePanel es={false} file={null} options={null} screenPassed={false}/>);
    const es = renderToStaticMarkup(<MtLocalInversePanel es file={null} options={null} screenPassed={false}/>);
    expect(en).toContain("Preliminary 1D inversion");
    expect(es).toContain("Inversión 1D preliminar");
    expect(es).toContain("disabled");
  });
});
