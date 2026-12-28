import { createHash } from "node:crypto";
import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

test("MT exact selected-frequency values stay visible across scientific views", async ({ page }) => {
  await page.goto("/e2e/fixtures/mt-result-view.html");
  const frequency = page.getByRole("combobox", { name: "Selected frequency" });
  const table = page.getByTestId("mt-exact-values");
  await expect(table).toBeVisible();
  await frequency.selectOption("4");
  const actualMt = JSON.parse(readFileSync(resolve("src/test/fixtures/mt-actual.json"), "utf8"));
  const observed = actualMt.m06.screen.observed, predicted = actualMt.m06.inverse.methods["mt-lm"].predicted;
  for (const [component, label] of [["xy", "XY"], ["yx", "−YX"]] as const) {
    const row = table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: label, exact: true }) });
    await expect(row).toContainText(String(observed[component].real[4]));
    await expect(row).toContainText(String(observed[component].sigma_real_imag_ohm[4]));
    await expect(row).toContainText(String(predicted.real[4]));
    await expect(row).toContainText(String(observed[component].imag[4] - predicted.imag[4]));
  }
  await page.getByRole("combobox", { name: "Scientific view" }).selectOption("residual");
  await expect(table).toBeVisible();
  await expect(frequency).toHaveValue("4");
  await page.goto("/e2e/fixtures/mt-result-view.html?qc");
  await expect(table).toContainText("unavailable (QC only)");
  await expect(table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "−YX" }) })).toBeVisible();
});

test("selected seismic receiver and time link gathers, trace and case", async ({ page, request }) => {
  const response = await request.get("/data/v2/FWI_LAYERED/reference.json");
  expect(response.ok()).toBe(true);
  const run = await response.json();
  const format = (v: number) => new Intl.NumberFormat("en-US", { useGrouping: false, maximumSignificantDigits: 8 }).format(v);
  await page.goto("/app?case=FWI_LAYERED&view=observations");
  const source = page.getByLabel("Source position");
  const receiver = page.getByRole("combobox", { name: /Selected receiver/ });
  const time = page.getByLabel("Selected time sample");
  await expect(receiver).toBeVisible();
  await source.selectOption("2");
  await receiver.selectOption("8");
  await time.fill("120");
  const readout = page.getByTestId("seismic-sample-readout");
  await expect(readout).toContainText("S3 · R9");
  await expect(readout).toContainText(`${format(120 * run.dt)} s`);
  await expect(readout).toContainText(`Observed ${format(run.observed[2][8][120])}`);
  await expect(readout).toContainText(`Predicted ${format(run.methods["fwi-multiscale"].predicted[2][8][120])}`);
  await expect(readout).toContainText(`Residual ${format(run.methods["fwi-multiscale"].residual[2][8][120])}`);
  const gathers = page.getByTestId("seismic-linked-gathers").locator("figure.heatmap");
  await expect(gathers).toHaveCount(3);
  await expect(gathers.locator(".crosshair-v")).toHaveCount(3);
  const area = gathers.first().locator(".heatmap-area");
  await area.click({ position: { x: 12, y: 20 } });
  await expect(receiver).not.toHaveValue("8");
  await expect(time).not.toHaveValue("120");
  await page.getByRole("tab", { name: "Model", exact: true }).click();
  await page.getByRole("tab", { name: "Data", exact: true }).click();
  await expect(readout).toContainText("S3");
  await page.locator('select[data-control="case"]:visible').first().selectOption("FWI_NOISY");
  await page.getByRole("tab", { name: "Data", exact: true }).click();
  await expect(receiver).toHaveValue("20");
  await expect(time).toHaveValue("0");
  await expect(page.getByLabel("Source position")).toHaveValue("1");
});

test("selected MT frequency links response, signed residual and model views", async ({ page, request }) => {
  const response = await request.get("/data/v2/MT_CONDUCTIVE/reference.json");
  expect(response.ok()).toBe(true);
  const run = await response.json();
  const format = (v: number) => new Intl.NumberFormat("en-US", { useGrouping: false, maximumSignificantDigits: 8 }).format(v);
  await page.goto("/app?case=MT_CONDUCTIVE&view=observations");
  const frequency = page.getByLabel("Selected frequency [Hz]");
  await expect(frequency).toBeVisible();
  await page.getByLabel("Response quantity").selectOption("phase");
  await frequency.selectOption("4");
  const observed = run.observed.phase[4], predicted = run.methods["mt-lm"].predicted.phase[4];
  const residual = (((observed - predicted + 180) % 360) + 360) % 360 - 180;
  const selection = page.getByTestId("mt-frequency-selection");
  await expect(selection).toContainText(`${format(observed)} °`);
  await expect(selection).toContainText(`${format(predicted)} °`);
  await expect(selection).toContainText(`${format(residual)} °`);
  await expect(page.locator(".caos-plot-title").filter({ hasText: "Signed residual · observed − predicted" })).toBeVisible();
  await page.getByRole("tab", { name: "Model", exact: true }).click();
  await expect(frequency).toHaveValue("4");
  await frequency.selectOption("7");
  await page.getByRole("tab", { name: "Data", exact: true }).click();
  await expect(frequency).toHaveValue("7");
  await page.locator('select[data-control="case"]:visible').first().selectOption("MT_RESISTIVE");
  await expect(page.getByRole("region", { name: "Resistive cover / conductive basement" })).toBeVisible();
  await page.getByRole("tab", { name: "Data", exact: true }).click();
  await expect(frequency).toHaveValue("0");
});

test("physical survey plots expose axes, units and a symmetric signed residual scale", async ({ page }) => {
  await page.goto("/app");
  await expect(page.locator(".earth-scene canvas")).toBeVisible({ timeout: 30_000 });
  await page.locator('select[data-control="case"]:visible').first().selectOption("FWI_LAYERED");
  await expect(page.locator(".wave-stage canvas").first()).toBeVisible({ timeout: 60_000 });
  await page.getByRole("tab", { name: "Data", exact: true }).click();

  const views = page.locator('[data-instrument="data-view"] figure.heatmap');
  await expect(views).toHaveCount(3);
  const observed = views.filter({ hasText: "Observed" });
  const predicted = views.filter({ hasText: "Predicted" });
  const residual = views.filter({ hasText: "Residual" });
  await expect(observed).toContainText("Receiver position · m");
  await expect(observed).toContainText("Time · s");
  await expect(observed).toContainText("relative amplitude");
  await expect(predicted).toContainText("relative amplitude");
  await expect(residual).toContainText("relative amplitude");

  const legend = residual.locator(".scale-legend span");
  await expect(legend).toHaveCount(2);
  const lower = Number(await legend.nth(0).innerText());
  const upper = Number((await legend.nth(1).innerText()).split(" ")[0]);
  expect(lower).toBeLessThan(0);
  expect(upper).toBeGreaterThan(0);
  expect(lower + upper).toBeCloseTo(0, 10);
});

test("angle-step controls alter genuine 3D geometry and are absent from the FWI section", async ({ page }) => {
  await page.goto("/app");
  await expect(page.locator(".earth-scene canvas")).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "Experiment controls", exact: true }).click();
  await page.getByText("View controls: threshold, cut and rotation", { exact: true }).click();
  const step = page.locator('input[type="range"][aria-label="Angle step"]');
  await expect(step).toBeVisible();
  const scene = page.locator(".earth-scene canvas");
  const before = createHash("sha256").update(await scene.screenshot()).digest("hex");
  await step.fill("30");
  await expect(step).toHaveValue("30");
  await page.getByRole("button", { name: "Rotate right", exact: true }).click();
  await expect.poll(async () => createHash("sha256").update(await scene.screenshot()).digest("hex"))
    .not.toBe(before);

  await page.locator('select[data-control="case"]:visible').first().selectOption("FWI_LAYERED");
  await expect(page.locator(".wave-stage canvas").first()).toBeVisible({ timeout: 60_000 });
  await expect(page.locator('input[type="range"][aria-label="Angle step"]')).toHaveCount(0);
  await expect(page.locator(".wave-stage")).toContainText("Distance · m");
  await expect(page.locator(".wave-stage")).toContainText("Depth · m");
});
