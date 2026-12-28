import type { MethodSummary, Variant } from "../science";
import { metricValue } from "./metrics";

/** Compare only model RMSE on the same exported case/condition and target. */
export function pairedModelError(variant: Variant, baseline: string, contender: string) {
  if (baseline === contender) return { reason: "same-method" } as const;
  const a = variant.methods[baseline], b = variant.methods[contender];
  if (!a?.target || !b?.target) return { reason: "missing-target" } as const;
  const sameTarget = (x: NonNullable<MethodSummary["target"]>, y: NonNullable<MethodSummary["target"]>) =>
    x.quantity === y.quantity && x.units === y.units && x.dimensionality === y.dimensionality &&
    x.provenance === y.provenance;
  if (!sameTarget(a.target, b.target)) return { reason: "different-target" } as const;
  const reference = metricValue(a.metrics.model_rmse), value = metricValue(b.metrics.model_rmse);
  if (reference === undefined || value === undefined || reference < 0 || value < 0)
    return { reason: "missing-metric" } as const;
  return { reason: "comparable", reference, value, delta: value - reference,
    ratio: reference > 0 ? value / reference : null, target: a.target } as const;
}
