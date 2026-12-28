import data from "../../../docs/validation/mimir-heldout-paired-2026-12-13.json";

export type MimirBenchmark = keyof typeof data.benchmarks;

/** Export the original paired row and its evaluation protocol without recomputing scores. */
export function mimirSeedReceipt(benchmark: MimirBenchmark, seed: number) {
  const group = data.benchmarks[benchmark];
  const row = group.seed_rows.find(r => r.seed === seed);
  if (!row) throw new RangeError("Unknown paired seed");
  return {
    schema: "geophysics.mimir-paired-seed/v1",
    status: data.status,
    benchmark, source: data.source, protocol: data.protocol, row,
    cohort_metrics: group.metrics,
  };
}
