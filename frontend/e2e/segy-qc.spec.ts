import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
const fixtures = JSON.parse(readFileSync(new URL("../src/test/fixtures/segy-rev1-qc.json", import.meta.url), "utf8")) as
  { base64: string; qc: { source_sha256: string } }[];

for (const lang of ["en", "es"] as const) test(`local SEG-Y gather and trace ${lang}`, async ({ page }) => {
  await page.addInitScript(language => localStorage.setItem("caos.lang", language), lang);
  const posts: string[] = [];
  page.on("request", request => { if (request.method() === "POST") posts.push(request.url()); });
  const fixture = fixtures[2];
  await page.goto("/app?instrument=segy-qc");
  await page.getByLabel(lang === "es" ? "Archivo SEG-Y local" : "Local SEG-Y file").setInputFiles({
    name: "control.sgy", mimeType: "application/octet-stream", buffer: Buffer.from(fixture.base64, "base64"),
  });
  await page.getByLabel("SHA-256").fill(fixture.qc.source_sha256);
  for (const [label, value] of lang === "es" ? [["Fuentes únicas", "2"], ["Receptores únicos", "2"], ["Intervalo [µs]", "1000"], ["Muestras por traza", "4"], ["Factor de coordenadas", "-100"]] :
    [["Unique sources", "2"], ["Unique receivers", "2"], ["Sample interval [µs]", "1000"], ["Samples per trace", "4"], ["Coordinate scalar", "-100"]])
    await page.getByLabel(label, { exact: true }).fill(value);
  await page.getByRole("button", { name: lang === "es" ? "Verificar e inspeccionar" : "Verify and inspect" }).click();
  await expect(page.getByRole("heading", { name: lang === "es" ? "Inventario de trazas verificado" : "Verified trace inventory" })).toBeVisible();
  await expect(page.getByRole("img", { name: lang === "es" ? "Registro de fuente por tiempo y distancia" : "Source gather by time and offset" })).toBeVisible();
  await page.getByLabel(lang === "es" ? "Índice de traza (desde cero)" : "Trace index (zero-based)").fill("3");
  await page.getByLabel(lang === "es" ? "Índice de muestra" : "Sample index").fill("2");
  await expect(page.getByRole("status")).toContainText("-3");
  expect(posts).toEqual([]);
});
