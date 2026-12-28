import { createHash } from "node:crypto";
import { closeSync, ftruncateSync, mkdirSync, openSync, readFileSync, unlinkSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";

const output = process.env.MAGNETIC_RESULT_QA_OUTPUT!;
const evidence = join(output, "evidence");
mkdirSync(evidence, { recursive: true });

function descriptor(data: number[] | boolean[], dtype: "float64" | "int64" | "bool", shape: number[]) {
  const bytes = Buffer.alloc(data.length * (dtype === "bool" ? 1 : 8));
  data.forEach((value, index) => {
    if (dtype === "bool") bytes.writeUInt8(value ? 1 : 0, index);
    else if (dtype === "float64") bytes.writeDoubleLE(Number(value), index * 8);
    else bytes.writeBigInt64LE(BigInt(Number(value)), index * 8);
  });
  return { dtype, shape, data, sha256: createHash("sha256").update(bytes).digest("hex") };
}

const sourceBytes = Buffer.from("Structural-only browser fixture. This is not a geophysical acquisition.\n", "utf8");
const values = [0.001, 0.003, 0.002, 0.006, 0.004, 0.001, 0.008, 0.005, 0.002, 0.004, 0.007, 0.003];
const indices = Array.from({ length: values.length }, (_, index) => index);
const observations = Array.from({ length: 12 }, (_, row) => {
  const line = Math.floor(row / 4), sample = row % 4;
  const observed = 12 + line * 4 + sample;
  const predicted = observed - (sample % 2 ? 1.25 : 0.75);
  return {
    row, row_id: `QA-L${line}-S${sample}`, group_id: `QA-L${line}`,
    xyz_m: [sample * 25, line * 50, 120], usable: true, qc_reason: null,
    role: row >= 8 ? "outer" : "development", observed_nT: [observed],
    predicted_nT: [predicted], residual_nT: [observed - predicted],
  };
});
const rawView = {
  schema: "magnetic-local-result-view-1",
  source: {
    id: "e2e-structural-only", original_sha256: createHash("sha256").update(sourceBytes).digest("hex"),
    original_bytes: sourceBytes.length, scope: "complete_acquisition", rights: "private_user_supplied",
  },
  generation_sha256: "b".repeat(64), configuration_sha256: "c".repeat(64),
  quantity: "linear_tmi_nT", components: ["scalar"],
  coordinate_frame: { axes: "ENU", coordinate_unit: "m", vertical_positive: "up" },
  rows: observations,
  mesh: {
    origin_m: descriptor([0, 0, -300], "float64", [3]),
    widths_x_m: descriptor([25, 25, 25], "float64", [3]),
    widths_y_m: descriptor([50, 50], "float64", [2]),
    widths_z_m: descriptor([100, 100], "float64", [2]),
    active: descriptor(Array(12).fill(true), "bool", [12]),
  },
  model: {
    chi_si: descriptor(values, "float64", [12]),
    active_indices: descriptor(indices, "int64", [12]),
    mesh_sha256: "d".repeat(64),
    sha256: descriptor(values, "float64", [12]).sha256,
  },
  selected: "candidate-00",
  candidates: Array.from({ length: 16 }, (_, index) => ({
    id: `candidate-${String(index).padStart(2, "0")}`, beta: 0.0001 * 10 ** Math.floor(index / 2),
    penalty: index % 2 ? "sparse_smallness" : "l2",
    folds: Array.from({ length: 3 }, (_, fold) => index === 0
      ? { fold, status: "converged", reason: null, n_rows: 1, n_components: 1, phi_d: 1, rms_nT: 1, normalized_rms: 1, kkt_inf: 0, model_sha256: "a".repeat(64) }
      : { fold, status: "failed", reason: "wall_cap", n_rows: 0, n_components: 0, phi_d: null, rms_nT: null, normalized_rms: null, kkt_inf: null, model_sha256: null }),
    status: index === 0 ? "complete" : "failed", score: index === 0 ? 1 : null,
  })),
  metrics: {
    development: { n_rows: 8, n_components: 8, phi_d: 8.5, rms_nT: 1.0307764064044151, normalized_rms: 1.0307764064044151 },
    outer: { n_rows: 4, n_components: 4, phi_d: 4.25, rms_nT: 1.0307764064044151, normalized_rms: 1.0307764064044151 },
    l2_baseline: "candidate-00", sparse_comparison: null,
  },
  history: [
    { candidate: "candidate-00", fold: -1, phase: "l2", outer_iteration: 0, inner_iteration: 0, beta: 0.0001, epsilon_q: 0, phi_d: 20, phi_regularizer: 2, objective: 20.0002, kkt_inf: 0.1, model_sha256: "b".repeat(64), status: "iterating" },
    { candidate: "candidate-00", fold: -1, phase: "l2", outer_iteration: 1, inner_iteration: 1, beta: 0.0001, epsilon_q: 0, phi_d: 12, phi_regularizer: 2, objective: 12.0002, kkt_inf: 0.05, model_sha256: "c".repeat(64), status: "iterating" },
    { candidate: "candidate-00", fold: -1, phase: "l2", outer_iteration: 2, inner_iteration: 2, beta: 0.0001, epsilon_q: 0, phi_d: 8, phi_regularizer: 2, objective: 8.0002, kkt_inf: 0.01, model_sha256: "e".repeat(64), status: "converged" },
  ],
  diagnostics: { reason: null, resolution_kind: "none", resolution_arrays: null, resources: null },
  claims: { full_method_accepted: false, field_source_verified: false, geology_truth_known: false, online_admitted: false },
  provenance: {
    seal_sha256: "1".repeat(64), source_record_sha256: "2".repeat(64), observations_sha256: "3".repeat(64),
    noise_sha256: "4".repeat(64), optimizer_source: "f".repeat(64), engine_epoch: "structural-only fixture",
  },
  sensitivity: null, sensitivity_reason: "not computed in this structural fixture",
  resolution_interpretation: "Structural test data have no scientific interpretation.",
};

async function loadFixture(page: import("@playwright/test").Page) {
  await page.goto("/app?instrument=magnetic-survey-result");
  await expect(page.getByRole("heading", { name: "Inspect an inversion bundle" })).toBeVisible();
  const openFiles = page.getByRole("button", { name: "Open result files" });
  if (await openFiles.isVisible()) await openFiles.click();
  await page.getByLabel("M04 result-view.json").setInputFiles({
    name: "structural-only-result-view.json", mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(rawView), "utf8"),
  });
  await page.getByLabel("Exact original acquisition file").setInputFiles({
    name: "structural-only-not-an-acquisition.txt", mimeType: "text/plain", buffer: sourceBytes,
  });
  await page.getByRole("button", { name: "Verify and inspect" }).click();
}

test("spatial_coverage_links_original_rows", async ({ page }) => {
  await loadFixture(page);
  const coverage = page.getByTestId("m04-spatial-coverage");
  await expect(coverage.getByRole("img", { name: "Magnetic acquisition coverage by partition" })).toBeVisible();
  await coverage.getByRole("combobox", { name: "Coverage class" }).selectOption("outer");
  await expect(coverage.locator("svg g")).toHaveCount(4);
  await coverage.getByRole("combobox", { name: "Coverage row" }).selectOption("QA-L2-S2");
  await expect(coverage).toContainText("QA-L2-S2");
  await expect(page.getByTestId("m04-linked-observation-view").locator("p[aria-live=polite]")).toContainText("QA-L2-S2");
  await expect(page.getByTestId("m04-line-profile").getByRole("combobox", { name: "Source group" })).toHaveValue("QA-L2");
  await expect(page.getByTestId("m04-residual-spectrum").getByRole("combobox", { name: "Source group" })).toHaveValue("QA-L2");
  await page.getByTestId("m04-linked-observation-view").locator('svg g[role="button"]').first().focus();
  await expect(coverage.getByRole("combobox", { name: "Coverage class" })).toHaveValue("all");
});

test("linked_physical_views", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const page = await context.newPage(), errors: string[] = [], writes: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => { if (request.method() !== "GET") writes.push(request.method()); });
  try {
    await loadFixture(page);
    const survey = page.getByTestId("m04-linked-observation-view");
    const model = page.getByTestId("m04-linked-model-view");
    await expect(survey).toBeVisible();
    await expect(model).toBeVisible();
    await expect(survey.locator('svg g[role="button"]')).toHaveCount(12);
    const volumeCanvas = model.getByTestId("m04-physical-3d-volume").locator("canvas");
    await expect(volumeCanvas).toHaveCount(1);
    await expect(model.getByRole("img", { name: "Sequential susceptibility color scale in dimensionless SI units" })).toBeVisible();
    await expect(model.locator("svg rect")).toHaveCount(6);
    await expect(page.getByTestId("m04-objective-history").locator("polyline")).toHaveCount(1);
    await expect(page.getByTestId("m04-local-source-identity")).toContainText("known geology");

    const row = survey.locator('svg g[role="button"]').first();
    await row.focus();
    await expect(survey.locator("p[aria-live='polite']")).toContainText("QA-L0-S0");
    await row.press("Space");
    await expect(survey.locator("p[aria-live='polite']")).toContainText("QA-L0-S0");
    await row.press("Enter");
    await expect(survey.locator("p[aria-live='polite']")).toContainText("QA-L0-S0");
    const initialVolume = await volumeCanvas.screenshot();
    const angle = model.locator(".range-control input[type=range]").first();
    await angle.focus();
    await angle.press("End");
    await expect(angle).toHaveValue("350");
    await expect(model.getByTestId("m04-physical-3d-volume")).toHaveAttribute("data-angle", "350");
    expect(await volumeCanvas.screenshot()).not.toEqual(initialVolume);
    const lightThemeVolume = await volumeCanvas.screenshot();
    await page.getByRole("button", { name: "Toggle light / dark" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect.poll(async () => (await volumeCanvas.screenshot()).equals(lightThemeVolume)).toBe(false);
    await page.screenshot({ path: join(evidence, "m04-linked-result-desktop.png"), fullPage: true });
    await model.getByTestId("m04-physical-3d-volume").scrollIntoViewIfNeeded();
    await page.screenshot({ path: join(evidence, "m04-linked-volume-dark-desktop.png") });

    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
    await page.screenshot({ path: join(evidence, "m04-linked-result-phone.png"), fullPage: true });
    expect(errors).toEqual([]);
    expect(writes).toEqual([]);
  } finally {
    await context.close();
  }
});

test("phone_file_controls_and_reduced_motion", async ({ browser }) => {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  try {
    await loadFixture(page);
    await expect(page.getByTestId("m04-linked-observation-view")).toBeVisible();
    await expect(page.getByRole("button", { name: "Start orbit" })).toBeDisabled();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
    await page.screenshot({ path: join(evidence, "m04-linked-result-phone-reduced-motion.png"), fullPage: true });
  } finally {
    await context.close();
  }
});

test("rejects_a_source_with_different_bytes", async ({ page }) => {
  await page.goto("/app?instrument=magnetic-survey-result");
  await page.getByLabel("M04 result-view.json").setInputFiles({
    name: "structural-only-result-view.json", mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(rawView), "utf8"),
  });
  await page.getByLabel("Exact original acquisition file").setInputFiles({
    name: "different-bytes.txt", mimeType: "text/plain", buffer: Buffer.alloc(sourceBytes.length, 0x78),
  });
  await page.getByRole("button", { name: "Verify and inspect" }).click();
  await expect(page.getByRole("alert")).toContainText("SHA-256");
  await expect(page.getByTestId("m04-linked-observation-view")).toHaveCount(0);
});

test("rejects_an_oversized_view_before_parsing", async ({ page }) => {
  await page.goto("/app?instrument=magnetic-survey-result");
  const oversizedPath = join(evidence, "over-limit-result-view.json");
  const descriptor = openSync(oversizedPath, "w");
  try {
    ftruncateSync(descriptor, 64 * 1024 ** 2 + 1);
  } finally {
    closeSync(descriptor);
  }
  try {
    await page.getByLabel("M04 result-view.json").setInputFiles(oversizedPath);
    await page.getByLabel("Exact original acquisition file").setInputFiles({
      name: "small-source.txt", mimeType: "text/plain", buffer: Buffer.from("x"),
    });
    await page.getByRole("button", { name: "Verify and inspect" }).click();
    await expect(page.getByRole("alert")).toContainText("64 MiB limit");
    await expect(page.getByTestId("m04-linked-observation-view")).toHaveCount(0);
  } finally {
    unlinkSync(oversizedPath);
  }
});

test("replays_the_solver_export_without_a_browser_recalculation", async ({ page }) => {
  const viewPath = process.env.GEOPHYSICS_M04_RESULT_VIEW;
  const originalPath = process.env.GEOPHYSICS_M04_ORIGINAL;
  test.skip(!viewPath || !originalPath, "Set both paths to the verified local solver export and its exact acquisition.");
  const writes: string[] = [];
  page.on("request", request => { if (request.method() !== "GET") writes.push(request.method()); });
  await page.goto("/app?instrument=magnetic-survey-result");
  const openFiles = page.getByRole("button", { name: "Open result files" });
  if (await openFiles.isVisible()) await openFiles.click();
  await page.getByLabel("M04 result-view.json").setInputFiles(viewPath!);
  await page.getByLabel("Exact original acquisition file").setInputFiles(originalPath!);
  await page.getByRole("button", { name: "Verify and inspect" }).click();
  await expect(page.getByTestId("m04-local-source-identity")).toContainText("070ff0b6fcc7e26c9d30701b871987fc841a7a0cf0fc73f58187dec93fabdd94");
  await expect(page.getByText("Selected candidate beta-1000-l2")).toBeVisible();
  await expect(page.getByText("Outer RMS 20.64966 nT")).toBeVisible();
  await expect(page.getByTestId("m04-linked-observation-view").locator('svg g[role="button"]')).toHaveCount(288);
  await expect(page.getByTestId("m04-line-profile").locator("svg circle")).toHaveCount(48);
  await expect(page.getByTestId("m04-residual-spectrum").locator("svg polyline")).toHaveCount(1);
  const model = page.getByTestId("m04-linked-model-view");
  await expect(model.getByTestId("m04-physical-3d-volume").locator("canvas")).toHaveCount(1);
  await model.locator('.range-control input[type=range]').first().press("End");
  await expect(model.getByTestId("m04-physical-3d-volume")).toHaveAttribute("data-angle", "350");
  expect(writes).toEqual([]);
});

test("replays_solver_resolution_columns_on_the_physical_mesh", async ({ page }) => {
  const viewPath = process.env.GEOPHYSICS_M04_RESOLUTION_VIEW;
  const originalPath = process.env.GEOPHYSICS_M04_RESOLUTION_ORIGINAL;
  test.skip(!viewPath || !originalPath, "Set the verified solver export and its exact source.");
  await page.goto("/app?instrument=magnetic-survey-result");
  const open = page.getByRole("button", { name: "Open result files" });
  if (await open.isVisible()) await open.click();
  await page.getByLabel("M04 result-view.json").setInputFiles(viewPath!);
  await page.getByLabel("Exact original acquisition file").setInputFiles(originalPath!);
  await page.getByRole("button", { name: "Verify and inspect" }).click();
  const section = page.getByTestId("m04-local-resolution");
  await expect(section).toBeVisible();
  await expect(section.locator("canvas")).toHaveCount(1);
  const select = section.getByLabel("Perturbed active cell");
  await expect(select.locator("option")).toHaveCount(8);
  const before = await section.locator("p[aria-live]").textContent();
  await select.selectOption("7");
  await expect(section.locator("p[aria-live]")).not.toHaveText(before!);
  await expect(section).toContainText("not represent posterior uncertainty");
  const sensitivity = page.getByTestId("m04-local-sensitivity");
  await expect(sensitivity).toBeVisible();
  await expect(sensitivity.locator("canvas")).toHaveCount(1);
  await sensitivity.getByLabel("Sensitivity measure").selectOption("whitened");
  await expect(sensitivity).toContainText("1 / SI");
});

test("replays_an_exact_total_solver_export", async ({ page }) => {
  const viewPath = process.env.GEOPHYSICS_M04_EXACT_VIEW;
  const originalPath = process.env.GEOPHYSICS_M04_EXACT_ORIGINAL;
  test.skip(!viewPath || !originalPath, "Set the exact-total solver view and its original acquisition.");
  const view = JSON.parse(readFileSync(viewPath!, "utf8"));
  expect(view.quantity).toBe("exact_total_anomaly_nT");
  const writes: string[] = [];
  page.on("request", request => { if (request.method() !== "GET") writes.push(request.method()); });
  await page.goto("/app?instrument=magnetic-survey-result");
  const open = page.getByRole("button", { name: "Open result files" });
  if (await open.isVisible()) await open.click();
  await page.getByLabel("M04 result-view.json").setInputFiles(viewPath!);
  await page.getByLabel("Exact original acquisition file").setInputFiles(originalPath!);
  await page.getByRole("button", { name: "Verify and inspect" }).click();
  await expect(page.getByTestId("m04-local-source-identity")).toContainText(view.source.original_sha256);
  await expect(page.getByText(`Selected candidate ${view.selected}`)).toBeVisible();
  await expect(page.getByTestId("m04-linked-observation-view").locator('svg g[role="button"]')).toHaveCount(view.rows.length);
  const sensitivity = page.getByTestId("m04-local-sensitivity");
  await expect(sensitivity.locator("canvas")).toHaveCount(1);
  await sensitivity.getByLabel("Sensitivity measure").selectOption("whitened");
  await expect(sensitivity).toContainText("1 / SI");
  await expect(page.getByTestId("m04-local-resolution").locator("canvas")).toHaveCount(1);
  expect(writes).toEqual([]);
});

test("replays_source_bound_local_csv_linear_result", async ({ page }) => {
  const viewPath = process.env.GEOPHYSICS_M04_CSV_VIEW;
  const originalPath = process.env.GEOPHYSICS_M04_CSV_ORIGINAL;
  test.skip(!viewPath || !originalPath, "Set the source-bound local CSV view and original.");
  const view = JSON.parse(readFileSync(viewPath!, "utf8"));
  expect(view.quantity).toBe("linear_tmi_nT");
  const writes: string[] = [];
  page.on("request", request => { if (request.method() !== "GET") writes.push(request.method()); });
  await page.goto("/app?instrument=magnetic-survey-result");
  const open = page.getByRole("button", { name: "Open result files" });
  if (await open.isVisible()) await open.click();
  await page.getByLabel("M04 result-view.json").setInputFiles(viewPath!);
  await page.getByLabel("Exact original acquisition file").setInputFiles(originalPath!);
  await page.getByRole("button", { name: "Verify and inspect" }).click();
  await expect(page.getByTestId("m04-local-source-identity")).toContainText(view.source.original_sha256);
  await expect(page.getByText(`Selected candidate ${view.selected}`)).toBeVisible();
  await expect(page.getByTestId("m04-linked-observation-view").locator('svg g[role="button"]')).toHaveCount(view.rows.length);
  await expect(page.getByTestId("m04-local-resolution").locator("canvas")).toHaveCount(1);
  await expect(page.getByTestId("m04-local-sensitivity").locator("canvas")).toHaveCount(1);
  expect(writes).toEqual([]);
});

for (const lang of ["en", "es"] as const) test(`explains_the_user_survey_intake_${lang}`, async ({ page }) => {
  await page.addInitScript(language => localStorage.setItem("caos.lang", language), lang);
  await page.goto("/app?instrument=magnetic-survey-result");
  const open = page.getByRole("button", { name: lang === "es" ? "Abrir archivos de resultados" : "Open result files" });
  if (await open.isVisible()) await open.click();
  await page.getByText(lang === "es" ? "Calcular con su levantamiento" : "Calculate with your survey", { exact: true }).click();
  await expect(page.getByText(/run_magnetic_survey.py intake --metadata/)).toBeVisible();
  await expect(page.getByText(lang === "es" ? /Abra result-view.json del directorio/ : /Open result-view.json from the result directory/)).toBeVisible();
});
