import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";

for (const lang of ["en", "es"] as const) test(`MIMIR paired comparison ${lang}`, async ({ page }) => {
  await page.addInitScript(language => localStorage.setItem("caos.lang", language), lang);
  await page.goto("/benchmark");
  await page.getByRole("combobox", { name: lang === "es" ? "Familia" : "Family", exact: true }).selectOption("learned");
  await expect(page.getByRole("heading", { name: lang === "es" ? "MIMIR y tomografía clásica" : "MIMIR and classical tomography" })).toBeVisible();
  await page.getByLabel(lang === "es" ? "Conjunto" : "Benchmark", { exact: true }).selectOption("curvefault_lookalike");
  await page.getByLabel(lang === "es" ? "Semilla pareada" : "Paired seed").selectOption("2");
  await expect(page.getByRole("heading", { name: /20260541/ })).toBeVisible();
  await expect(page.getByRole("group", { name: lang === "es" ? "Error independiente de tiempo de viaje" : "Independent travel-time error" })).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: lang === "es" ? "Exportar semilla pareada y protocolo" : "Export paired seed and protocol" }).click();
  const file = await download;
  const receipt = JSON.parse(await readFile((await file.path())!, "utf8"));
  expect(receipt.schema).toBe("geophysics.mimir-paired-seed/v1");
  expect(receipt.benchmark).toBe("curvefault_lookalike");
  expect(receipt.row.seed).toBe(20260541);
});
