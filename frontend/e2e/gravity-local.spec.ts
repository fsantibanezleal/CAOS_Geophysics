import { expect, test } from "@playwright/test";

for (const lang of ["en", "es"] as const) test(`local gravity corrections ${lang}`, async ({ page }) => {
  await page.addInitScript(l => localStorage.setItem("caos-lang", l), lang);
  await page.goto("/app?instrument=gravity-local");
  const csv = "station_id,latitude_deg,longitude_deg,receiver_height_m,surface_height_m,gravity_mgal,gravity_sigma_mgal,receiver_sigma_m,surface_sigma_m,latitude_sigma_deg\nA,45,1,1234,1200,980250,0.1,0.2,0.3,0.001\nB,45,2,1234,1200,980260,0.1,0.2,0.3,0.001";
  await page.locator('input[type="file"]').setInputFiles({ name: "stations.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
  await page.getByLabel(/Source citation and rights|Cita y derechos de la fuente/).fill("Authored numerical control");
  await page.getByLabel(/Source kind|Tipo de fuente/).selectOption("synthetic_control");
  await page.getByLabel(/^(Calibration|Calibración)$/).selectOption("applied");
  await page.getByLabel(/^(Drift|Deriva)$/).selectOption("not_applicable");
  await page.getByLabel(/^(Tide|Marea)$/).selectOption("not_applicable");
  await page.getByLabel(/Instrument processing reference|Referencia de procesamiento instrumental/).fill("Synthetic control");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: /Calculate corrections|Calcular correcciones/ }).click();
  const result = page.getByTestId("gravity-local-result");
  await expect(result).toBeVisible();
  await result.getByRole("combobox").selectOption("1");
  await expect(result).toContainText("B");
  await result.getByText(/Uncertainty contributions|Contribuciones de incertidumbre/).click();
  const download = page.waitForEvent("download");
  await result.getByRole("button", { name: /Export calculation|Exportar cálculo/ }).click();
  expect((await download).suggestedFilename()).toBe("stations-gravity-corrections.json");
});
