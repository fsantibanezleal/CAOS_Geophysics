import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { chapters } from "../data/methods";
import { algorithmSources } from "../data/algorithm-sources";

describe("implementation source links", () => {
  it("covers each listed algorithm with real numerical sources", () => {
    const ids = chapters.flatMap(chapter => chapter.algorithms.map(algorithm => algorithm.id));
    expect(Object.keys(algorithmSources).sort()).toEqual([...new Set(ids)].sort());
    for (const source of Object.values(algorithmSources)) {
      expect(source.files.length).toBeGreaterThan(0);
      for (const file of source.files) expect(existsSync(resolve("../data-pipeline", file)), file).toBe(true);
    }
  });
});
