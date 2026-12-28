import { test, expect } from "@playwright/test";
import { join } from "node:path";

for (const lang of ["en", "es"] as const) test(`Madoi field observations ${lang}`, async ({ page }) => {
  await page.addInitScript(language => localStorage.setItem("caos.lang", language), lang);
  await page.goto("/app?instrument=madoi-magnetic");
  await expect(page.getByRole("heading", { name: lang === "es" ? "Levantamiento magnético de Madoi" : "Madoi magnetic survey" })).toBeVisible();
  const map = page.getByRole("img", { name: lang === "es" ? "Mapa geográfico magnético" : "Geographic magnetic survey map" });
  await expect(map.locator("circle")).toHaveCount(7192);
  if (process.env.MADOI_SCREENSHOT_DIR) await page.screenshot({ path: join(process.env.MADOI_SCREENSHOT_DIR, `madoi-${lang}.png`), fullPage: false });
  await page.getByLabel(lang === "es" ? "Capa del mapa" : "Map layer").selectOption("rocks");
  await expect(map.locator("circle")).toHaveCount(34);
  await expect(page.getByRole("table").locator("tbody tr")).toHaveCount(36);
  await page.getByRole("button", { name: lang === "es" ? "Ver fila 8" : "View row 8" }).click();
  await expect(page.getByTestId("selected-observation")).toContainText("MD-4");
});
