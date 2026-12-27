import { createHash } from "node:crypto";
import { describe, expect, it, vi } from "vitest";
import { verifyMagneticLocalView, verifyOriginalBytes } from "../api/magnetic-local-result";

function descriptor(data: number[] | boolean[], dtype: "float64" | "int64" | "bool", shape: number[]) {
  const bytes = new Uint8Array(data.length * (dtype === "bool" ? 1 : 8)), view = new DataView(bytes.buffer);
  data.forEach((value, index) => {
    if (dtype === "bool") view.setUint8(index, value ? 1 : 0);
    else if (dtype === "float64") view.setFloat64(index * 8, Number(value), true);
    else view.setBigInt64(index * 8, BigInt(Number(value)), true);
  });
  return { dtype, shape, data, sha256: createHash("sha256").update(bytes).digest("hex") };
}

function view() {
  return {
    schema: "magnetic-local-result-view-1",
    source: { id: "local-control", original_sha256: "a".repeat(64), original_bytes: 6, scope: "complete_acquisition", rights: "private_user_supplied" },
    generation_sha256: "b".repeat(64), configuration_sha256: "c".repeat(64),
    quantity: "linear_tmi_nT", components: ["scalar"],
    coordinate_frame: { axes: "ENU", coordinate_unit: "m", vertical_positive: "up" },
    rows: [
      { row: 0, row_id: "r0", group_id: "g0", xyz_m: [0, 0, 0], usable: true, qc_reason: null, role: "outer", observed_nT: [2], predicted_nT: [1], residual_nT: [1] },
      { row: 1, row_id: "r1", group_id: "g1", xyz_m: [1, 0, 0], usable: true, qc_reason: null, role: "development", observed_nT: [3], predicted_nT: [2], residual_nT: [1] },
    ],
    mesh: { origin_m: descriptor([0, 0, -1], "float64", [3]), widths_x_m: descriptor([1], "float64", [1]), widths_y_m: descriptor([1], "float64", [1]), widths_z_m: descriptor([1], "float64", [1]), active: descriptor([true], "bool", [1]) },
    model: { chi_si: descriptor([0.001], "float64", [1]), active_indices: descriptor([0], "int64", [1]), mesh_sha256: "d".repeat(64), sha256: descriptor([0.001], "float64", [1]).sha256 },
    selected: "candidate-00", candidates: Array.from({ length: 16 }, (_, index) => ({
      id: `candidate-${String(index).padStart(2, "0")}`, beta: 0.0001 * 10 ** Math.floor(index / 2),
      penalty: index % 2 ? "sparse_smallness" : "l2", folds: Array.from({ length: 3 }, (_, fold) => index === 0
        ? { fold, status: "converged", reason: null, n_rows: 1, n_components: 1, phi_d: 1, rms_nT: 1, normalized_rms: 1, kkt_inf: 0, model_sha256: "a".repeat(64) }
        : { fold, status: "failed", reason: "wall_cap", n_rows: 0, n_components: 0, phi_d: null, rms_nT: null, normalized_rms: null, kkt_inf: null, model_sha256: null }),
      status: index === 0 ? "complete" : "failed", score: index === 0 ? 1 : null,
    })),
    metrics: {
      development: { n_rows: 1, n_components: 1, phi_d: 1, rms_nT: 1, normalized_rms: 1 },
      outer: { n_rows: 1, n_components: 1, phi_d: 1, rms_nT: 1, normalized_rms: 1 },
      l2_baseline: "candidate-00", sparse_comparison: null,
    }, history: [], diagnostics: { reason: null, resolution_kind: "none", resolution_arrays: null, resources: null },
    claims: { full_method_accepted: false, field_source_verified: false, geology_truth_known: false, online_admitted: false },
    provenance: {
      seal_sha256: "1".repeat(64), source_record_sha256: "2".repeat(64), observations_sha256: "3".repeat(64),
      noise_sha256: "4".repeat(64), optimizer_source: "f".repeat(64), engine_epoch: "{}",
    }, sensitivity: null, sensitivity_reason: "not computed", resolution_interpretation: "No resolution result is present.",
  };
}

describe("portable M04 local result projection", () => {
  it("checks physical and whitened sensitivity vectors against active cells", async () => {
    const document = view() as Record<string, any>;
    document.schema = "magnetic-local-result-view-2";
    document.sensitivity = { kind: "development_column_l2", physical_nT_per_si: descriptor([12], "float64", [1]),
      whitened_per_si: descriptor([6], "float64", [1]) };
    await expect(verifyMagneticLocalView(document)).resolves.toBeDefined();
    document.sensitivity.whitened_per_si = descriptor([-6], "float64", [1]);
    await expect(verifyMagneticLocalView(document)).rejects.toThrow(/sensitivity/);
    document.sensitivity.whitened_per_si = descriptor([6], "float64", [1]);
    document.schema = "magnetic-local-result-view-1";
    await expect(verifyMagneticLocalView(document)).rejects.toThrow(/sensitivity/);
  });
  it("verifies local resolution and rejects inconsistent free-face responses", async () => {
    const document = view() as Record<string, any>;
    document.diagnostics = { reason: null, resolution_kind: "local_fixed_objective", resources: null,
      resolution_arrays: {
        free_indices: descriptor([0], "int64", [1]), selected_indices: descriptor([0], "int64", [1]),
        point_spread: descriptor([0.75], "float64", [1]), matrix: descriptor([0.75], "float64", [1]),
        diagonal: descriptor([0.75], "float64", [1]), singular_values: descriptor([2], "float64", [1]),
      } };
    await expect(verifyMagneticLocalView(document)).resolves.toBeDefined();
    document.diagnostics.resolution_arrays.point_spread = descriptor([0.5], "float64", [1]);
    await expect(verifyMagneticLocalView(document)).rejects.toThrow(/matrix linkage/);
    document.diagnostics.resolution_arrays.free_indices = null;
    await expect(verifyMagneticLocalView(document)).rejects.toThrow(/locked rows/);
  });
  it("checks physical row linkage, axes, descriptor hashes and false claims", async () => {
    const checked = await verifyMagneticLocalView(view());
    expect(checked.rows[0]).toMatchObject({ row_id: "r0", role: "outer", observed_nT: [2], predicted_nT: [1], residual_nT: [1] });
    expect(checked.model.chi_si.data).toEqual([0.001]);
    expect(Object.values(checked.claims).every(value => value === false)).toBe(true);
  });

  it("binds the loaded result to the exact original file bytes", async () => {
    const original = new TextEncoder().encode("source"), document = view();
    document.source.original_sha256 = createHash("sha256").update(original).digest("hex");
    const checked = await verifyMagneticLocalView(document);
    await expect(verifyOriginalBytes(new File([original], "source.csv"), checked)).resolves.toBeUndefined();
    await expect(verifyOriginalBytes(new File(["xxxxxx"], "source.csv"), checked)).rejects.toThrow("SHA-256");
  });

  it.each(["array_hash", "residual_sign", "claimed_acceptance", "unknown_field"])("refuses %s tampering", async attack => {
    const changed = structuredClone(view()) as Record<string, any>;
    if (attack === "array_hash") changed.mesh.origin_m.sha256 = "0".repeat(64);
    if (attack === "residual_sign") changed.rows[0].residual_nT[0] = -1;
    if (attack === "claimed_acceptance") changed.claims.field_source_verified = true;
    if (attack === "unknown_field") changed.extra = "not in the contract";
    await expect(verifyMagneticLocalView(changed)).rejects.toThrow();
  });

  it("binds model SHA and dimensions to the exact susceptibility descriptor", async () => {
    const changed = structuredClone(view()) as Record<string, any>;
    changed.model.sha256 = "e".repeat(64);
    await expect(verifyMagneticLocalView(changed)).rejects.toThrow(/model digest/);
    const wrongShape = structuredClone(view()) as Record<string, any>;
    wrongShape.model.chi_si.shape = [1, 1];
    await expect(verifyMagneticLocalView(wrongShape)).rejects.toThrow(/array shape/);
  });

  it("rejects aggregate numeric payloads above the preallocation budget", async () => {
    const changed = structuredClone(view()) as Record<string, any>;
    changed.mesh.widths_x_m = descriptor(Array(8192).fill(1), "float64", [8192]);
    changed.mesh.widths_y_m = descriptor(Array(8192).fill(1), "float64", [8192]);
    changed.mesh.widths_z_m = descriptor([1], "float64", [1]);
    changed.mesh.active = descriptor(Array(8192).fill(true), "bool", [8192]);
    changed.model.chi_si = descriptor(Array(8192).fill(0.001), "float64", [8192]);
    changed.model.active_indices = descriptor(Array.from({ length: 8192 }, (_, index) => index), "int64", [8192]);
    await expect(verifyMagneticLocalView(changed)).rejects.toThrow(/array size or descriptor/);
  });

  it.each(["metric_nan", "missing_outer_metrics", "candidate_not_selected", "unbounded_shape", "malformed_history", "candidate_fold_score", "candidate_complete_mismatch", "outer_row_count", "outer_rms_mismatch", "development_rms_mismatch", "history_objective_mismatch"]) ("refuses malformed scientific view envelope: %s", async attack => {
    const changed = structuredClone(view()) as Record<string, any>;
    if (attack === "metric_nan") changed.metrics.outer.rms_nT = Number.NaN;
    if (attack === "missing_outer_metrics") delete changed.metrics.outer;
    if (attack === "candidate_not_selected") changed.selected = "unknown-candidate";
    if (attack === "unbounded_shape") changed.mesh.widths_x_m.shape = [1, 1, 1, 1, 1];
    if (attack === "malformed_history") changed.history = [{ objective: "not-a-number" }];
    if (attack === "candidate_fold_score") changed.candidates[0].score = 99;
    if (attack === "candidate_complete_mismatch") { changed.candidates[1].status = "complete"; changed.candidates[1].score = 1; }
    if (attack === "outer_row_count") changed.metrics.outer.n_rows = 2;
    if (attack === "outer_rms_mismatch") changed.metrics.outer.rms_nT = 2;
    if (attack === "development_rms_mismatch") changed.metrics.development.rms_nT = 2;
    if (attack === "history_objective_mismatch") changed.history = [{ candidate: "candidate-00", fold: -1, phase: "l2", outer_iteration: 0, inner_iteration: 0, beta: 0.0001, epsilon_q: 0, phi_d: 1, phi_regularizer: 2, objective: 8, kkt_inf: 0.001, model_sha256: "a".repeat(64), status: "converged" }];
    await expect(verifyMagneticLocalView(changed)).rejects.toThrow();
  });

  it("rejects an oversized original before reading any file bytes", async () => {
    const file = { size: 128 * 1024 ** 2 + 1, arrayBuffer: vi.fn() } as unknown as File;
    const checked = await verifyMagneticLocalView(view());
    await expect(verifyOriginalBytes(file, checked)).rejects.toThrow(/128 MiB limit/);
    expect(file.arrayBuffer).not.toHaveBeenCalled();
  });
});
