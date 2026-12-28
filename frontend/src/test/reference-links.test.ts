import { describe, expect, it } from "vitest";
import { referenceRoute } from "../lib/reference-links";

const base = "https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/";
describe("in-app reference navigation", () => {
  it("routes supported documents, notebook pairs and method anchors", () => {
    expect(referenceRoute(new URL(base + "docs/guides/06_api.md"))).toContain("doc=");
    expect(referenceRoute(new URL(base + "notebooks/es/04-mt/01-mt-response-observables.ipynb")))
      .toContain("notebooks%2Fen%2F04-mt");
    expect(referenceRoute(new URL(base + "docs/wiki/methods/m01-m06.md#m04-induction"))).toContain("method=M04");
  });
  it("leaves external and unsupported targets external", () => {
    expect(referenceRoute(new URL("https://example.org/docs/guides/a.md"))).toBeUndefined();
    expect(referenceRoute(new URL(base + "data-pipeline/learning.py"))).toBeUndefined();
    expect(referenceRoute(new URL(base + "docs/guides/%FF.md"))).toBeUndefined();
  });
});
