import { expect, test } from "@playwright/test";
import { createHash } from "node:crypto";

test("lazy 3D workbench renders before the scientific acceptance gate measures it", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.goto("/app");

  const scene = page.locator(".earth-scene[role=img]");
  await expect(scene).toBeVisible({ timeout: 30_000 });
  const canvas = scene.locator("canvas");
  await expect(canvas).toBeVisible({ timeout: 30_000 });
  await expect.poll(() => canvas.evaluate((element) => element.width)).toBeGreaterThan(1);
  await expect(page.locator('[data-state="loading"]')).toHaveCount(0);
  await expect.poll(async () => Number(await scene.getAttribute("data-visible-cells"))).toBeGreaterThan(0);
  expect(pageErrors).toEqual([]);
});

test("Focus preserves the selected scientific group across same-document history", async ({ page }) => {
  const expectFocusViewportShare = async () => {
    const share = await page.locator(".caos-cw-focus [data-instrument]").evaluate((element) => {
      const rect = element.getBoundingClientRect();
      const width = Math.max(0, Math.min(window.innerWidth, rect.right) - Math.max(0, rect.left));
      const height = Math.max(0, Math.min(window.innerHeight, rect.bottom) - Math.max(0, rect.top));
      return (width * height) / (window.innerWidth * window.innerHeight);
    });
    expect(share).toBeGreaterThanOrEqual(0.8);
  };
  await page.goto("/app?case=GRAVITY_INTRUSION");
  await expect(page.locator('[data-instrument="model-view"][data-state="available"]')).toBeVisible({ timeout: 30_000 });
  await page.getByRole("tab", { name: "Data", exact: true }).click();
  await expect(page).toHaveURL(/view=observations/);
  await expect(page.locator('[data-instrument="data-view"][data-state="available"]')).toBeVisible();

  // The shell changes Focus in place; add the same-document history entry a browser can traverse.
  await page.evaluate(() => {
    const next = new URL(window.location.href);
    next.searchParams.set("focus", "1");
    window.history.pushState(window.history.state, "", next);
    window.dispatchEvent(new PopStateEvent("popstate", { state: window.history.state }));
  });
  const focusStage = page.locator(".caos-cw-focus");
  await expect(focusStage).toHaveAttribute("data-focus-group", "observations");
  await expect(focusStage.locator('[data-instrument="data-view"][data-state="available"]')).toBeVisible();
  await expectFocusViewportShare();

  await page.goBack({ waitUntil: "commit" });
  await expect(page).toHaveURL(/view=observations/);
  await expect(page.locator(".caos-cw-focus")).toHaveCount(0);
  await expect(page.locator('[data-instrument="data-view"][data-state="available"]')).toBeVisible();

  await page.goForward({ waitUntil: "commit" });
  await expect(focusStage).toHaveAttribute("data-focus-group", "observations");
  await expect(focusStage.locator('[data-instrument="data-view"][data-state="available"]')).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(focusStage.locator('[data-instrument="data-view"][data-state="available"]')).toBeVisible();
  await expectFocusViewportShare();
  await expect(page.getByRole("button", { name: "Back to the App" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Controls" })).toBeVisible();
  await page.getByRole("button", { name: "Back to the App" }).click();
  await expect(page).toHaveURL(/view=observations/);
  await expect(page.locator('[data-instrument="data-view"][data-state="available"]')).toBeVisible();
});

test("Focus gives interpretation evidence the full instrument width", async ({ page }) => {
  await page.goto("/app?case=GRAVITY_INTRUSION");
  await page.getByRole("tab", { name: "Interpretation", exact: true }).click();
  await page.getByRole("button", { name: "Open this case in focus mode" }).click();
  const evidence = page.locator(".caos-cw-focus .case-evidence");
  await expect(evidence).toBeVisible();
  const share = await evidence.evaluate((element) => {
    const rect = element.getBoundingClientRect();
    const width = Math.max(0, Math.min(window.innerWidth, rect.right) - Math.max(0, rect.left));
    const height = Math.max(0, Math.min(window.innerHeight, rect.bottom) - Math.max(0, rect.top));
    return (width * height) / (window.innerWidth * window.innerHeight);
  });
  expect(share).toBeGreaterThanOrEqual(0.8);
});

test("nested signed property contours remain legible at desktop and mobile sizes", async ({ page }, testInfo) => {
  const scene = page.locator(".earth-scene[role=img]");
  for (const viewport of [
    { name: "desktop", width: 1440, height: 1000 },
    { name: "mobile", width: 390, height: 844 },
  ]) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.goto("/app");
    const canvas = scene.locator("canvas");
    await expect(canvas).toBeVisible({ timeout: 30_000 });
    await expect.poll(() => canvas.evaluate((element) => element.width)).toBeGreaterThan(100);
    await expect.poll(async () => Number(await scene.getAttribute("data-visible-cells"))).toBeGreaterThan(0);
    await page.locator(".earth-view").screenshot({
      path: testInfo.outputPath(`earth-contours-${viewport.name}.png`),
      animations: "disabled",
    });
  }
});

test("methodology links to the bilingual M01-M13 repository wiki", async ({ page }) => {
  await page.goto("/methodology");
  const link = page.getByRole("link", { name: "Open the bilingual methods wiki" });
  await expect(link).toBeVisible();
  await expect(link).toHaveAttribute(
    "href",
    "https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/docs/wiki/README.md",
  );
});

test("survey markers follow recorded station spacing and distinct cases render distinct fields", async ({ page }, testInfo) => {
  await page.goto("/app");
  const scene = page.locator(".earth-scene");
  const canvas = scene.locator("canvas");
  await expect(canvas).toBeVisible({ timeout: 30_000 });
  await expect(scene).toHaveAttribute("data-survey-glyph-diameter-m", /\d+/);
  const firstDiameter = Number(await scene.getAttribute("data-survey-glyph-diameter-m"));
  expect(firstDiameter).toBeGreaterThan(0);
  expect(firstDiameter).toBeCloseTo(29.03225, 2);
  const gravityImage = await canvas.screenshot({ path: testInfo.outputPath("gravity-intrusion-canvas.png") });
  const gravityDigest = createHash("sha256").update(gravityImage).digest("hex");
  await page.locator(".earth-view").screenshot({ path: testInfo.outputPath("gravity-intrusion-workbench.png") });

  await page.locator('select[aria-label="Geological case"]').selectOption("MAGNETIC_DYKE");
  await expect(scene.locator(".scene-label strong")).toHaveText("Dipping dyke swarm");
  await expect.poll(async () => createHash("sha256").update(await canvas.screenshot()).digest("hex")).not.toBe(gravityDigest);
  const magneticImage = await canvas.screenshot({ path: testInfo.outputPath("magnetic-dyke-canvas.png") });
  await page.locator(".earth-view").screenshot({ path: testInfo.outputPath("magnetic-dyke-workbench.png") });
  expect(createHash("sha256").update(magneticImage).digest("hex")).not.toBe(gravityDigest);
});

test("browser decodes the compressed FWI artifact and renders its wavefield", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.goto("/app");
  await expect(page.locator(".earth-scene canvas")).toBeVisible({ timeout: 30_000 });
  await page.locator('select[aria-label="Geological case"]').selectOption("FWI_LAYERED");
  const wavefield = page.locator(".seismic-view canvas").first();
  await expect(wavefield).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText(/invalid gzip data/i)).toHaveCount(0);
  await page.getByRole("combobox", { name: "Experiment", exact: true }).selectOption("noise");
  await expect(wavefield).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText(/invalid gzip data|HTTP 404/i)).toHaveCount(0);
  expect(pageErrors).toEqual([]);
});
