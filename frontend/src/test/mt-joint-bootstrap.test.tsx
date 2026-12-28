import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import actual from "./fixtures/mt-actual.json";
import { parseMtResult } from "../api/mt-contracts";
import { mtJointBootstrap } from "../components/mt-joint-bootstrap";
import { MtJointBootstrap } from "../components/MtJointBootstrap";

describe("M06 paired conditional bootstrap", () => {
  it("preserves paired seeds and computes sample covariance in log coordinates", () => {
    const result = mtJointBootstrap({
      samples: [[1, Math.exp(2)], [Math.E, Math.E], [Math.exp(2), 1]],
      successful_seeds: [17, 19, 23]
    }, [2, 3]);
    expect(result.points.map(p => p.seed)).toEqual([17, 19, 23]);
    expect(result.covariance).toBeCloseTo(-1);
    expect(result.correlation).toBeCloseTo(-1);
    expect(result.points[1].rho).toEqual([Math.E, Math.E]);
  });

  it("reports undefined dependence for constant layers and insufficient draws", () => {
    expect(mtJointBootstrap({ samples: [[10, 2], [10, 3]], successful_seeds: [1, 2] }, [10, 2]))
      .toMatchObject({ covariance: 0, correlation: null });
    expect(mtJointBootstrap({ samples: [[10, 2]], successful_seeds: [1] }, [10, 2]))
      .toMatchObject({ covariance: null, correlation: null });
    expect(mtJointBootstrap({ samples: [], successful_seeds: [] }, [10, 2]).points).toEqual([]);
  });

  it("rejects unpaired, duplicate, unbounded and nonfinite draws", () => {
    for (const value of [
      { samples: [[1, 2]], successful_seeds: [] },
      { samples: [[1, 2], [2, 3]], successful_seeds: [1, 1] },
      { samples: [[1, Infinity]], successful_seeds: [1] },
      { samples: [[0, 2]], successful_seeds: [1] },
      { samples: [[1, 2, 3]], successful_seeds: [1] }
    ]) expect(() => mtJointBootstrap(value, [1, 2])).toThrow();
    expect(() => mtJointBootstrap({ samples: [], successful_seeds: [] }, [1])).toThrow();
  });

  it("keeps halfspace results free of a two-layer plot and renders bilingual paired inspection", () => {
    const method = structuredClone(parseMtResult(actual.m06).inverse!.methods["mt-lm"]);
    expect(renderToStaticMarkup(<MtJointBootstrap method={method} es={false} />)).toBe("");
    method.model = [100, 200];
    method.uncertainty.samples = [[90, 210], [110, 190]];
    method.uncertainty.successful_seeds = [10, 20];
    expect(renderToStaticMarkup(<MtJointBootstrap method={method} es={false} />)).toContain("Paired layer uncertainty");
    expect(renderToStaticMarkup(<MtJointBootstrap method={method} es />)).toContain("Incertidumbre conjunta de capas");
  });
});
