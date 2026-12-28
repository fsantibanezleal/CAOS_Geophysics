import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { pairedModelError } from "../data/paired-benchmark";
import type { Catalog } from "../science";

const catalog = JSON.parse(readFileSync(resolve("public/data/v2/catalog.json"), "utf8")) as Catalog;

describe("paired benchmark target contract", () => {
  it("compares the same exported case and condition", () => {
    const variant = catalog.cases.find(c => c.id === "GRAVITY_INTRUSION")!.variants[0];
    const result = pairedModelError(variant, "l2", "irls");
    expect(result.reason).toBe("comparable");
    if (result.reason !== "comparable") throw new Error("expected comparable");
    expect(result.delta).toBeCloseTo(variant.methods.irls.metrics.model_rmse as number - (variant.methods.l2.metrics.model_rmse as number));
    expect(result.ratio).toBeLessThan(1);
  });
  it("rejects column versus volume, missing metrics and zero-denominator ratios", () => {
    const variant = catalog.cases.find(c => c.id === "LEARNED_CNN")!.variants[0];
    expect(pairedModelError(variant, "l2", "cnn").reason).toBe("different-target");
    expect(pairedModelError(variant, "l2", "autoencoder").reason).toBe("different-target");
    const zero = structuredClone(variant);
    zero.methods.l2.metrics.model_rmse = 0;
    expect(pairedModelError(zero, "l2", "irls")).toMatchObject({ reason: "comparable", ratio: null });
    delete zero.methods.irls.metrics.model_rmse;
    expect(pairedModelError(zero, "l2", "irls").reason).toBe("missing-metric");
    expect(pairedModelError(zero, "l2", "l2").reason).toBe("same-method");
  });
});
