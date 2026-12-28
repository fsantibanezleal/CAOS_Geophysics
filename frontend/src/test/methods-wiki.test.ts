import { describe, expect, it } from "vitest";
import { wikiSections } from "../components/MethodsWiki";
import a from "../../../docs/wiki/methods/m01-m06.md?raw";
import b from "../../../docs/wiki/methods/m07-m13.md?raw";
import aEs from "../../../docs/wiki/methods/m01-m06.es.md?raw";
import bEs from "../../../docs/wiki/methods/m07-m13.es.md?raw";

describe("methods wiki", () => {
  it.each([[a, b], [aEs, bEs]])("retains every method and its scientific content", (first, second) => {
    const sections = wikiSections(first, second);
    expect(sections.map(s => s.id)).toEqual(Array.from({ length: 13 }, (_, i) => "M" + String(i + 1).padStart(2, "0")));
    for (const section of sections) {
      expect(section.body.length).toBeGreaterThan(500);
      expect(section.body).toMatch(/### /);
    }
  });
});
