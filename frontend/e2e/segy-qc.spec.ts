import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { acousticSegyControl } from "../src/test/fixtures/segy-fwi-control";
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

test("prepare acoustic input from a verified local SEG-Y", async ({page}) => {
  const {buffer,initial,hash}=acousticSegyControl();
  await page.goto("/app?instrument=segy-qc");
  await page.getByLabel("Local SEG-Y file").setInputFiles({name:"line.sgy",mimeType:"application/octet-stream",buffer:Buffer.from(buffer)});
  await page.getByLabel("SHA-256").fill(hash);
  for(const [label,value] of [["Unique sources","3"],["Unique receivers","20"],["Sample interval [µs]","500"],["Samples per trace","512"],["Coordinate scalar","-100"]])
    await page.getByLabel(label,{exact:true}).fill(value);
  await page.getByRole("button",{name:"Verify and inspect"}).click();
  await page.getByText("Prepare canonical acoustic input",{exact:true}).click();
  await page.getByLabel("Case ID").fill("control");
  await page.getByLabel("Source citation").fill("Authored control");
  await page.getByLabel("Rights",{exact:true}).selectOption("CC0");
  await page.getByLabel("Source scope").selectOption("synthetic-control");
  await page.getByLabel("Initial velocity file").setInputFiles({name:"initial.f32",mimeType:"application/octet-stream",buffer:Buffer.from(initial)});
  for(const label of ["Source and receiver depths are 75 m","Amplitudes match Deepwave scalar point sources","Source wavelet is Ricker with peak at 1.5/f"])
    await page.getByLabel(label).check();
  const pending=page.waitForEvent("download");
  await page.getByRole("button",{name:"Prepare input ZIP"}).click();
  expect((await pending).suggestedFilename()).toBe("control-fwi-input.zip");
  await expect(page.getByRole("status").filter({hasText:"Input archive prepared"})).toBeVisible();
});
