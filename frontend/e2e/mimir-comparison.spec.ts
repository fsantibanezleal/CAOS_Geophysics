import { test, expect } from "@playwright/test";

for (const lang of ["en", "es"] as const) test(`MIMIR paired comparison ${lang}`, async ({ page }) => {
  await page.addInitScript(language => localStorage.setItem("caos.lang", language), lang);
  await page.goto("/benchmark");
  await page.getByRole("combobox", { name: lang === "es" ? "Familia" : "Family", exact: true }).selectOption("learned");
  await expect(page.getByRole("heading", { name: lang === "es" ? "MIMIR y tomografía clásica" : "MIMIR and classical tomography" })).toBeVisible();
  await page.getByLabel(lang === "es" ? "Conjunto" : "Benchmark", { exact: true }).selectOption("curvefault_lookalike");
  await page.getByLabel(lang === "es" ? "Semilla pareada" : "Paired seed").selectOption("2");
  await expect(page.getByRole("heading", { name: /20260541/ })).toBeVisible();
  await expect(page.getByRole("group", { name: lang === "es" ? "Error independiente de tiempo de viaje" : "Independent travel-time error" })).toBeVisible();
});
