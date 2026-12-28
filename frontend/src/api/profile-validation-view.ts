import type { ParsedProfile } from "./profile-local-contracts";

const finite = (v: unknown): number | null => typeof v === "number" && Number.isFinite(v) ? v : null;

/** Inspect frozen predictive scores. Travel-time baselines retain individual predictions. */
export function profileValidationView(profile: ParsedProfile, fold: number) {
  const model = profile.models[fold];
  if (!model) return [];
  if (profile.method === "ert") {
    const engine = profile.result.engine_report as Record<string, unknown>;
    const baseline = engine.baseline as Record<string, unknown> | undefined;
    const block = engine.blocked_validation as Record<string, unknown> | undefined;
    return [
      { name: "interleaved", model: finite(model.report.heldout_log_r_rmse),
        baseline: finite(baseline?.heldout_log_r_rmse), improvement: finite(model.report.heldout_improvement_vs_homogeneous) },
      ...(block ? [{ name: "central_block", model: finite(block.heldout_log_r_rmse),
        baseline: finite(block.baseline_heldout_log_r_rmse), improvement: finite(block.improvement_vs_homogeneous) }] : []),
    ];
  }
  const baseline = model.report.baseline_predicted_t_s;
  if (!Array.isArray(baseline) || baseline.length !== model.observed.length) return [];
  const groups = new Map<number, number[]>();
  for (const row of model.held) {
    const shot = profile.rows[row][0];
    const group = groups.get(shot);
    if (group) group.push(row); else groups.set(shot, [row]);
  }
  const score = (name: string, rows: number[]) => {
    let a = 0, b = 0;
    for (const i of rows) {
      const base = finite(baseline[i]);
      if (base === null || base <= 0) return null;
      a += (model.predicted[i] - model.observed[i]) ** 2;
      b += (base - model.observed[i]) ** 2;
    }
    const m = 1000 * Math.sqrt(a / rows.length), h = 1000 * Math.sqrt(b / rows.length);
    return { name, model: m, baseline: h, improvement: h > 0 ? 1 - m / h : null };
  };
  return [score("all_held", model.held), ...Array.from(groups, ([shot, rows]) => score(String(shot), rows))]
    .filter((v): v is NonNullable<typeof v> => v !== null);
}
