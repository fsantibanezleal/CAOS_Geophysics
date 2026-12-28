import { test, expect } from "@playwright/test";

for (const lang of ["en", "es"] as const) test(`Ivrea gravity stations ${lang}`, async ({ page }) => {
  await page.addInitScript(language => localStorage.setItem("caos.lang", language), lang);
  await page.goto("/app?instrument=ivrea-gravity");
  await expect(page.getByRole("heading", { name: lang === "es" ? "Estaciones gravimétricas de Ivrea" : "Ivrea gravity stations" })).toBeVisible();
  const map = page.getByRole("img", { name: lang === "es" ? "Mapa de estaciones de Ivrea" : "Ivrea station map" });
  await expect(map.locator("circle")).toHaveCount(206);
  await page.getByLabel(lang === "es" ? "Magnitud del mapa" : "Mapped quantity").selectOption("6");
  await page.getByRole("combobox", { name: lang === "es" ? "Estación" : "Station", exact: true }).selectOption({ value: "7" });
  await expect(page.getByText(lang === "es" ? /Índice original 8/ : /Source index 8/)).toBeVisible();
  const slab = page.getByRole("img", { name: lang === "es" ? "Comparación de reducciones gravimétricas" : "Gravity reduction comparison" });
  await expect(slab.locator("circle")).toHaveCount(206);
  const density = page.getByRole("slider", { name: lang === "es" ? /Densidad de comparación/ : /Comparison density/ });
  await density.fill("3000");
  await expect(page.locator("p[aria-live=polite]")).toContainText("25.604 mGal");
});
