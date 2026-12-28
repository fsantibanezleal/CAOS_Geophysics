import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { FwiAdmission } from "../api/fwi-local-contracts";
import { fwiReceiverFit } from "../api/fwi-receiver-fit";
import { FwiReceiverFitReview } from "../components/FwiReceiverFitReview";

const fixture = { manifest: { request: { observed: { shape: [2, 3, 2] }, acquisition: {
  sources_m: [[300, 75], [800, 75]], receivers_m: [[75, 75], [100, 75], [125, 75]]
} }, active_receivers: [true, false, true] }, arrays: {
  observed: Float32Array.from([1, 1, 2, 2, 0, 0, 4, 4, 1, 1, 1, 1]),
  "fwi-l2-predicted": Float32Array.from([0, 0, 1, 1, 1, 1, 2, 2, 1, 1, 0, 0]),
  "fwi-multiscale-predicted": Float32Array.from([1, 1, 2, 2, 0, 0, 4, 4, 1, 1, 1, 1])
} } as unknown as FwiAdmission;

describe("FWI receiver fit", () => {
  it("pools energies rather than averaging ratios and preserves zero-energy and signed errors", () => {
    const fit = fwiReceiverFit(fixture, 0);
    expect(fit.rows[0].methods["fwi-l2"].relativeMse).toBe(1);
    expect(fit.rows[2].methods["fwi-l2"].relativeMse).toBeNull();
    expect(fit.rows[2].methods["fwi-l2"].meanSignedResidual).toBe(-1);
    expect(fit.pooled["fwi-l2"].fitted).toBe(2);
    expect(fit.pooled["fwi-l2"].withheld).toBe(.25);
    expect(fwiReceiverFit(fixture, 1).pooled["fwi-multiscale"].fitted).toBe(0);
    expect(() => fwiReceiverFit(fixture, 2)).toThrow();
  });
  it.each([false, true])("renders roles and both schedules, Spanish=%s", es => {
    const html = renderToStaticMarkup(createElement(FwiReceiverFitReview, { admitted: fixture, shot: 0, receiver: 1, onReceiver: () => {}, es }));
    expect(html).toContain("fwi-l2"); expect(html).toContain("fwi-multiscale");
    expect(html).toContain(es ? "Reservado" : "Withheld"); expect(html).toContain('aria-pressed="true"');
    expect(html).toContain("n/a");
  });
});
