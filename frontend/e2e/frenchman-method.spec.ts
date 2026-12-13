import { test, expect } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const evidence = resolve(process.env.CAOS_TEMP_ROOT ?? "node_modules/.frenchman-method-qa");
mkdirSync(evidence, { recursive: true });

test("Frenchman measured-profile analytic-signal controls and export", async ({ page }, testInfo) => {
  const startedAt = Date.now();
  const pageErrors: string[] = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  await page.goto("/app?instrument=frenchman-flat");
  const section = page.getByTestId("frenchman-profile-analytic-signal");
  await expect(section.getByRole("heading", { name: "1D profile analytic-signal amplitude" })).toBeVisible();
  const sliders = section.locator('input[type="range"]');
  await expect(sliders).toHaveCount(2);
  await sliders.nth(0).scrollIntoViewIfNeeded();
  await sliders.nth(0).press("ArrowLeft");
  await expect(sliders.nth(0)).toHaveValue("195");
  await sliders.nth(1).press("ArrowRight");
  await expect(sliders.nth(1)).toHaveValue("33");
  await section.getByRole("button", { name: "Run analytic signal with selected settings" }).click();
  await expect(section.getByRole("status")).toContainText("background browser worker");
  const interactionStartedAt = Date.now();
  await sliders.nth(0).press("ArrowLeft");
  await expect(sliders.nth(0)).toHaveValue("190");
  await sliders.nth(1).press("ArrowRight");
  await expect(sliders.nth(1)).toHaveValue("35");
  expect(Date.now() - interactionStartedAt).toBeLessThan(2_000);
  await expect(section.getByText(/Mean analyzed resampling interval/)).toBeVisible();
  await expect(section.getByText(/Duplicate-position rows excluded\s+[1-9]/)).toBeVisible();
  await expect(section.getByText(/Displayed result calculated with 195 ft \/ 33 samples/)).toBeVisible();
  await sliders.nth(0).press("ArrowRight");
  await sliders.nth(1).press("ArrowLeft");
  await expect(sliders.nth(0)).toHaveValue("195");
  await expect(sliders.nth(1)).toHaveValue("33");
  console.log(`Frenchman profile calculation and visible diagnostics: ${((Date.now() - startedAt) / 1000).toFixed(1)} s`);
  await expect(section.getByText(/\(33-point\)/)).toBeVisible();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    section.getByRole("button", { name: "Download derived signal and derivatives CSV" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("USGS-Frenchman-Flat-A-1d-analytic-signal.csv");
  const stream = await download.createReadStream();
  if (!stream) throw new Error("The browser did not provide the derived CSV stream.");
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const csv = Buffer.concat(chunks);
  expect(csv.toString("utf8", 0, 512)).toContain("source_profile_gzip_sha256:");
  expect(csv.toString("utf8", 0, 512)).toContain("analytic-signal/v1");
  expect(csv.toString("utf8")).toContain("continuation_height_m: 59.436");
  expect(csv.toString("utf8")).toContain("peak_window_samples: 33");
  writeFileSync(resolve(evidence, "frenchman-profile-A-analytic-signal.csv"), csv);

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.screenshot({ path: resolve(evidence, "frenchman-analytic-signal-desktop.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  await page.screenshot({ path: resolve(evidence, "frenchman-analytic-signal-phone.png"), fullPage: true });
  expect(pageErrors).toEqual([]);
  testInfo.attach("derived-csv", { body: csv, contentType: "text/csv" });
});
