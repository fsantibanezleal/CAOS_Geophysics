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
  await result.locator('input[type="file"]').setInputFiles({name:"geometry.csv",mimeType:"text/csv",buffer:Buffer.from("station_id,easting_m,northing_m,mask,mask_reason\nA,0,0,false,\nB,10,10,false,\n")});
  await result.getByLabel(/Metric CRS|CRS métrico/).fill("Local metric grid");
  await result.getByLabel(/Mapping reference|Referencia del mapeo/).fill("Authored control geometry");
  await result.getByLabel(/Source-free region reference|Referencia de región libre de fuentes/).fill("Synthetic control");
  await result.getByLabel(/Fixed-geometry uncertainty reference|Referencia de incertidumbre geométrica fija/).fill("Exact control coordinates");
  const handoff = page.waitForEvent("download");
  await result.getByRole("button", {name:/Export solver handoff|Exportar transferencia al solucionador/}).click();
  expect((await handoff).suggestedFilename()).toBe("gravity-transform-handoff.json");
});

test("corrected user stations open the browser source solver",async({page})=>{
  await page.goto("/app?instrument=gravity-local");
  const indices=Array.from({length:144},(_,i)=>i);
  const csv=["station_id,latitude_deg,longitude_deg,receiver_height_m,surface_height_m,gravity_mgal,gravity_sigma_mgal,receiver_sigma_m,surface_sigma_m,latitude_sigma_deg",
    ...indices.map(i=>`s${i},0,${i/1000},0,0,${978032.533590406+Math.sin(i/10)},0.1,0,0,0`)].join("\n");
  const geometry=["station_id,easting_m,northing_m,partition,mask_reason",
    ...indices.map(i=>`s${i},${i%12*100},${Math.floor(i/12)*100},${i%17===0?"holdout":"train"},`)].join("\n");
  await page.locator('input[type="file"]').setInputFiles({name:"stations.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel(/Source citation and rights/).fill("Authored control");
  await page.getByLabel(/Source kind/).selectOption("synthetic_control");
  await page.getByLabel(/^Calibration$/).selectOption("applied");
  await page.getByLabel(/^Drift$/).selectOption("not_applicable");
  await page.getByLabel(/^Tide$/).selectOption("not_applicable");
  await page.getByLabel(/Instrument processing reference/).fill("Synthetic SI control");
  await page.getByLabel(/Uncertainty model/).selectOption("independent");
  await page.getByRole("checkbox").check();
  await page.getByRole("button",{name:/Calculate corrections/}).click();
  await page.getByLabel(/Metric geometry and partition CSV/).setInputFiles({name:"geometry.csv",mimeType:"text/csv",buffer:Buffer.from(geometry)});
  await page.getByLabel(/Projected metric CRS/).fill("EPSG:32631");
  await page.getByLabel(/Coordinate mapping reference/).fill("Authored metric control");
  await page.getByRole("button",{name:/Open browser source fit/}).click();
  await expect(page.getByRole("heading",{name:"Equivalent-source calculation"})).toBeVisible();
  await page.getByText(/Correction and geometry provenance/).click();
  await expect(page.getByText(/Authored metric control/)).toBeVisible();
  await page.getByRole("checkbox",{name:/Coordinates are metric/}).check();
  await page.getByRole("button",{name:/Fit equivalent sources/}).click();
  await expect(page.getByRole("img",{name:"Metric equivalent-source grid"})).toBeVisible();
});

test("shared plate density reaches the source solver with provenance",async({page})=>{
  await page.goto("/app?instrument=gravity-local");
  const ids=Array.from({length:36},(_,i)=>i);
  const csv=["station_id,latitude_deg,longitude_deg,receiver_height_m,surface_height_m,gravity_mgal,gravity_sigma_mgal,receiver_sigma_m,surface_sigma_m,latitude_sigma_deg",
    ...ids.map(i=>`s${i},${Math.floor(i/6)/1000},${i%6/1000},1100,1000,${978032.533590406+Math.sin(i)},0.1,0,0,0`)].join("\n");
  const geometry=["station_id,easting_m,northing_m,partition,mask_reason",
    ...ids.map(i=>`s${i},${i%6*100},${Math.floor(i/6)*100},${i%11===0?"holdout":"train"},`)].join("\n");
  await page.locator('input[type="file"]').first().setInputFiles({name:"stations.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel(/Source citation and rights/).fill("Authored control");
  await page.getByLabel(/Source kind/).selectOption("synthetic_control");
  await page.getByLabel(/^Calibration$/).selectOption("applied");
  await page.getByLabel(/^Drift$/).selectOption("not_applicable");
  await page.getByLabel(/^Tide$/).selectOption("not_applicable");
  await page.getByLabel(/Instrument processing reference/).fill("Control");
  await page.getByLabel(/Density SD/).fill("25");
  await page.getByLabel(/Uncertainty model/).selectOption("independent");
  await page.getByRole("checkbox").check();
  await page.getByRole("button",{name:/Calculate corrections/}).click();
  await page.getByLabel(/Metric geometry and partition CSV/).setInputFiles({name:"geometry.csv",mimeType:"text/csv",buffer:Buffer.from(geometry)});
  await page.getByLabel(/Projected metric CRS/).fill("EPSG:32631");
  await page.getByLabel(/Coordinate mapping reference/).fill("Control mapping");
  await page.getByRole("checkbox",{name:/Plate density has one shared error/}).check();
  await page.getByLabel(/Shared density uncertainty reference/).fill("Density control");
  await page.getByRole("button",{name:/Open browser source fit/}).click();
  await expect(page.getByText(/Common plate-density covariance propagated/)).toBeVisible();
  await page.getByText(/Correction and geometry provenance/).click();
  await expect(page.getByText(/Density control/)).toBeVisible();
  await page.getByRole("checkbox",{name:/Coordinates are metric/}).check();
  await page.getByRole("button",{name:/Fit equivalent sources/}).click();
  await expect(page.getByRole("img",{name:"Metric equivalent-source grid"})).toBeVisible();
});
