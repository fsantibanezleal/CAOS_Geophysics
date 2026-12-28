import { test, expect } from "@playwright/test";

for (const lang of ["en", "es"] as const) test(`Truxton gravity QC ${lang}`, async ({ page }) => {
  await page.addInitScript(language => localStorage.setItem("caos.lang", language), lang);
  await page.goto("/app");
  const launch = page.getByRole("button", { name: lang === "es" ? "Inspeccionar control gravimétrico USGS de Truxton" : "Inspect USGS Truxton gravity QC" });
  await page.getByRole("button", { name: lang === "es" ? "Controles del experimento" : "Experiment controls" }).click();
  await launch.click();
  await expect(page.getByRole("heading", { name: lang === "es" ? "Control gravimétrico de Truxton" : "Truxton gravity field QC" })).toBeVisible();
  const map = page.getByRole("img", { name: lang === "es" ? "Mapa ENU de estaciones de Truxton" : "Truxton station ENU map" });
  await expect(map.locator("circle")).toHaveCount(149);
  await page.getByLabel(lang === "es" ? "Magnitud del mapa" : "Map quantity").selectOption("station_gravity_sd_mgal");
  await page.getByRole("combobox", { name: lang === "es" ? "Estación" : "Station", exact: true }).selectOption("7");
  await expect(page.getByRole("heading", { name: /TXT-AG16/ })).toBeVisible();
  await expect(page.getByRole("img", { name: lang === "es" ? "CBA frente a elevación" : "CBA versus elevation" }).locator("circle")).toHaveCount(149);
  await expect(page.getByRole("img", { name: lang === "es" ? "Desviación de gravedad por índice original" : "Station gravity SD by source index" }).locator("circle")).toHaveCount(149);
  await expect(page.getByText(lang === "es" ? /1,2843 m/ : /1\.2843 m/)).toBeVisible();
  const correlation = page.getByRole("slider", { name: lang === "es" ? /Correlación supuesta/ : /Assumed correlation/ });
  await correlation.focus();
  await correlation.press("End");
  await expect(page.getByText(lang === "es" ? "Correlación seleccionada" : "Selected correlation")).toBeVisible();
  await expect(page.getByText(lang === "es" ? "0,027718 mGal" : "0.027718 mGal", { exact: true })).toHaveCount(2);
  await page.getByRole("button", { name: lang === "es" ? "Volver a experimentos" : "Return to experiments" }).click();
  await expect(page).not.toHaveURL(/instrument=truxton-gravity-qc/);
});
