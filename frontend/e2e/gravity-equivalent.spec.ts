import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
const oracle=JSON.parse(readFileSync(resolve("src/api/gravity-equivalent-oracle.json"),"utf8")) as {stations:{id:string;x:number;y:number;z:number;value:number;sigma:number;partition:string}[]};

for(const lang of ["en","es"] as const) test(`user metric equivalent sources ${lang}`,async({page})=>{
  await page.addInitScript(l=>localStorage.setItem("caos-lang",l),lang);
  await page.goto("/app?instrument=gravity-equivalent");
  const csv=["station_id,easting_m,northing_m,upward_m,disturbance_mgal,sigma_mgal,partition,mask_reason",
    ...oracle.stations.map(s=>[s.id,s.x,s.y,s.z,s.value,s.sigma,s.partition,""] .join(","))].join("\n");
  await page.locator('input[type="file"]').setInputFiles({name:"metric.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel(/Source and geometry references|Referencias de fuente y geometría/).fill("Authored control geometry");
  await page.getByLabel(/Continuation height|Altura de continuación/).fill("400");
  await page.getByRole("checkbox").check();
  await page.getByRole("button",{name:/Fit equivalent sources|Ajustar fuentes equivalentes/}).click();
  await expect(page.getByRole("img",{name:/Metric equivalent-source grid|Grilla métrica de fuentes equivalentes/})).toBeVisible();
  await page.getByLabel(/Grid quantity|Magnitud de grilla/).selectOption("sigma");
  await page.getByLabel(/Station|Estación/).selectOption("3");
  await page.getByTestId("gravity-grid-continuation").getByRole("spinbutton").fill("600");
  await page.getByRole("button",{name:/Continue grid|Continuar grilla/}).click();
  await page.getByLabel(/Easting \[m\]|Este \[m\]/).fill("250");
  await page.getByLabel(/Northing \[m\]|Norte \[m\]/).fill("250");
  await page.getByLabel(/Upward \[m\]|Altura \[m\]/).fill("600");
  await page.getByRole("button",{name:/Evaluate point|Evaluar punto/}).click();
  await expect(page.getByRole("status").filter({hasText:/mGal/})).toBeVisible();
  await page.getByLabel(/Upward \[m\]|Altura \[m\]/).fill("0");
  await page.getByRole("button",{name:/Evaluate point|Evaluar punto/}).click();
  await expect(page.getByRole("status").filter({hasText:/downward_continuation/})).toBeVisible();
  const download=page.waitForEvent("download");
  await page.getByRole("button",{name:/Export result|Exportar resultado/}).click();
  expect((await download).suggestedFilename()).toBe("gravity-equivalent-result.json");
});
