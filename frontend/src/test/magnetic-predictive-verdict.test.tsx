import { renderToStaticMarkup } from "react-dom/server";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { verifyMagneticLocalView, type MagneticLocalView } from "../api/magnetic-local-result";
import { MagneticPredictiveVerdict } from "../components/MagneticPredictiveVerdict";

function control(development: number, outer: number): MagneticLocalView {
  return { metrics: { development: { rms_nT: development }, outer: { rms_nT: outer } } } as unknown as MagneticLocalView;
}

describe("M04 stored predictive verdict", () => {
  it("reports the observed split comparison without claiming acceptance", () => {
    const html = renderToStaticMarkup(<MagneticPredictiveVerdict view={control(2, 5)} es={false} />);
    expect(html).toContain("Scientific acceptance not established");
    expect(html).toContain("Outer RMS exceeds development RMS");
    expect(html).toContain("5 nT");
  });
  it("keeps the negative acceptance boundary for lower or equal scores", () => {
    for (const outer of [1, 2]) {
      const html = renderToStaticMarkup(<MagneticPredictiveVerdict view={control(2, outer)} es />);
      expect(html).toContain("Aceptación científica no establecida");
    }
  });
  it.skipIf(!process.env.GEOPHYSICS_M04_RESULT_VIEW)("renders the stored solver projection without recalculation", async () => {
    const view = await verifyMagneticLocalView(JSON.parse(readFileSync(process.env.GEOPHYSICS_M04_RESULT_VIEW!, "utf8")));
    const html = renderToStaticMarkup(<MagneticPredictiveVerdict view={view} es={false} />);
    expect(html).toContain("Scientific acceptance not established");
    expect(view.claims.full_method_accepted).toBe(false);
  });
});
